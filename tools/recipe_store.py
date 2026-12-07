"""Versioned recipe files. Standard-library filesystem code; no hardware access.

LabVIEW protocol: 60 newline-separated fields on stdin: action, save-as name,
selected filename, then 57 decimal values. Legacy 55-value requests are accepted
with both holdbacks Off. Reply is 61 tab-separated fields: OK/ERROR, name,
filename, message, then 57 decimal values. No shell interpolation.
"""
from pathlib import Path
import datetime as dt
import json
import math
import os
import re
import shutil
import sys
import tempfile
import uuid

ROOT=Path(r'C:\CVD_Recipes')
SUFFIX='.cvdrecipe.json'
APP={'version':'1.1.2','createdBy':'Zhikuan Zhang','created':'December 2026'}
UNITS={'temperature':'C','ramp':'C/min','dwell':'min','flow':'sccm'}

def safe_name(value):
    name=value.strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _-]{0,63}',name):
        raise ValueError('Recipe name: use 1-64 letters, numbers, spaces, underscores or hyphens; start with a letter or number.')
    if name.upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:
        raise ValueError('That recipe name is reserved by Windows; choose another name.')
    return name

def validate(values):
    if len(values)==55:values=list(values)+[0.,0.]  # Legacy recipe: dwell holdback disabled.
    if len(values)!=57:raise ValueError('Recipe must contain both zone recipes, MFC request and two dwell tolerances.')
    out=[float(v) for v in values]
    if not all(math.isfinite(x) for x in out):raise ValueError('Recipe values must be finite numbers.')
    for base,zone in [(0,'Left'),(27,'Right')]:
        targets=out[base:base+8];ramps=out[base+8:base+16];dwells=out[base+16:base+24]
        end,units,active=out[base+24:base+27]
        if any(abs(x)>3.4e38 for x in targets):raise ValueError(zone+' target exceeds the existing controller numeric range.')
        if any(not 0<=x<=5 for x in ramps):raise ValueError(zone+' ramp must be between 0 and 5 C/min.')
        if any(not 0<=x<=5999 for x in dwells):raise ValueError(zone+' dwell must be between 0 and 5999 minutes.')
        if end not in (1,2,3):raise ValueError(zone+' end action must be DWEL (1), SP2 (2), or RES (3).')
        if units!=1:raise ValueError(zone+' dwell units must be minutes.')
        if active!=int(active) or not 1<=active<=8:raise ValueError(zone+' active stages must be an integer from 1 to 8.')
    if not 0<=out[54]<=500:raise ValueError('Requested MFC flow must be between 0 and 500 sccm.')
    for value in out[55:57]:
        if value!=0 and not 1<=value<=3000:raise ValueError('Dwell tolerance: use 0 for Off, or 1-3000 C.')
    return out

def document(name,values,created=None):
    x=validate(values);now=dt.datetime.now(dt.timezone.utc).isoformat()
    zones={}
    for base,key in [(0,'left'),(27,'right')]:
        zones[key]={'targetsC':x[base:base+8],'rampsCPerMin':x[base+8:base+16],
                    'dwellsMin':x[base+16:base+24],'endType':int(x[base+24]),'activeStages':int(x[base+26]),'holdbackC':x[55 if key=='left' else 56]}
    return {'format':'cvd_furnace_recipe','schemaVersion':2,'name':safe_name(name),'application':APP,
            'createdUtc':created or now,'updatedUtc':now,'units':UNITS,'zones':zones,'requestedFlowSccm':x[54]}

def unpack(data):
    if not isinstance(data,dict) or data.get('format')!='cvd_furnace_recipe' or data.get('schemaVersion') not in (1,2):
        raise ValueError('Unsupported recipe file format or schema version.')
    if data.get('units')!=UNITS:raise ValueError('Recipe units do not match this control panel.')
    name=safe_name(data['name']);values=[]
    for key in ['left','right']:
        z=data['zones'][key]
        for field in ['targetsC','rampsCPerMin','dwellsMin']:
            v=z[field]
            if not isinstance(v,list) or len(v)!=8:raise ValueError('Each zone must contain eight targets, ramps, and dwells.')
            values.extend(v)
        values.extend([z['endType'],1,z['activeStages']])
    values.append(data['requestedFlowSccm'])
    values.extend([data['zones'][key]['holdbackC'] if data['schemaVersion']==2 else 0. for key in ['left','right']])
    return name,validate(values)

class Library:
    def __init__(self,root=ROOT):self.root=Path(root).resolve()
    def _file(self,path):
        p=Path(path).resolve()
        if p.parent!=self.root or not p.name.lower().endswith(SUFFIX):
            raise ValueError('Select a .cvdrecipe.json file directly inside '+str(self.root))
        return p
    def load(self,name,selected):
        path=self.root/(safe_name(name)+SUFFIX) if not selected or Path(selected).resolve()==self.root else Path(selected)
        path=self._file(path)
        if path.stat().st_size>131072:raise ValueError('Recipe file is too large.')
        data=json.loads(path.read_text(encoding='utf-8-sig'));loaded,values=unpack(data)
        if path.name.casefold()!=(loaded+SUFFIX).casefold():raise ValueError('Recipe name and filename differ; use Save as to rename recipes.')
        return loaded,path,values,'Loaded '+loaded+'. Review settings, Apply each zone, then Run; flow requires Apply flow.'
    def save(self,name,values):
        name=safe_name(name);values=validate(values);self.root.mkdir(parents=True,exist_ok=True)
        path=self._file(self.root/(name+SUFFIX));created=None;previous=None
        if path.exists():
            previous=json.loads(path.read_text(encoding='utf-8-sig'));unpack(previous);created=previous.get('createdUtc')
        data=document(name,values,created)
        if previous is not None:
            history=self.root/'history';history.mkdir(exist_ok=True)
            stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            shutil.copy2(path,history/(name+'_'+stamp+'_'+uuid.uuid4().hex[:6]+SUFFIX))
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.root,prefix='.recipe-',suffix='.tmp',delete=False) as f:
                temp=Path(f.name);json.dump(data,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
            os.replace(temp,path);temp=None
        finally:
            if temp is not None:temp.unlink(missing_ok=True)
        return name,path,values,'Saved '+name+' in '+str(self.root)+'. Existing versions are kept in history.'

def main():
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ValueError('Recipe request is too large.')
        fields=raw.decode('utf-8').splitlines()
        if len(fields) not in (58,60):raise ValueError('Invalid recipe request; expected 55 or 57 values.')
        action,name,selected=fields[:3];library=Library()
        if action=='save':name,path,values,message=library.save(name,fields[3:])
        elif action=='load':name,path,values,message=library.load(name,selected)
        else:raise ValueError('Unknown recipe operation.')
        result=['OK',name,str(path),message]+[format(x,'.17g') for x in values]
    except Exception as e:
        result=['ERROR','','','Recipe file error: '+str(e)]+['0']*57
    result=[s.replace('\t',' ').replace('\r',' ').replace('\n',' ') for s in result]
    sys.stdout.buffer.write(('\t'.join(result)).encode('utf-8'));sys.stdout.buffer.flush()

if __name__=='__main__':main()

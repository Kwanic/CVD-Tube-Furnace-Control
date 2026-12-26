"""Versioned recipe files. Standard-library filesystem code; no hardware access.

LabVIEW protocol: 60 newline-separated fields on stdin: action, save-as name,
previous filename, then 57 decimal values. Legacy 55-value requests are accepted
with both holdbacks Off. Reply is 61 tab-separated fields: OK/CANCEL/ERROR,
name, filename, message, then 57 decimal values. Only OK updates the editor.
Load always asks the operator to choose a file. No shell interpolation.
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
APP={'version':'2.0','createdBy':'Zhikuan Zhang','created':'December 2026'}
UNITS={'temperature':'C','ramp':'C/min','dwell':'min','flow':'sccm'}

PREVIEW_RAMP_MAX = 20
APPLY_RAMP_MAX = 5


def _ramp_notice(values):
    # Canonical wire format has 27 values per zone, including eight ramp entries.
    for base, zone in ((0, 'Left'), (27, 'Right')):
        for i in range(int(values[base + 26])):
            if values[base + 8 + i] > APPLY_RAMP_MAX:
                return (f'Preview only. {zone} stage {i + 1} exceeds {APPLY_RAMP_MAX} C/min. '
                        f'Apply and Run require all active ramps at or below {APPLY_RAMP_MAX} C/min.')
    return ''


def choose_recipe(root):
    """Use the Windows Open dialog without a dependency on Tk or pywin32."""
    import ctypes as c
    from ctypes import wintypes as w

    # OPENFILENAMEW from commdlg.h, including its pointer-sized fields.
    class OpenFileName(c.Structure):
        _fields_ = [
            ('lStructSize', w.DWORD), ('hwndOwner', w.HWND), ('hInstance', w.HINSTANCE),
            ('lpstrFilter', w.LPCWSTR), ('lpstrCustomFilter', w.LPWSTR),
            ('nMaxCustFilter', w.DWORD), ('nFilterIndex', w.DWORD),
            ('lpstrFile', w.LPWSTR), ('nMaxFile', w.DWORD),
            ('lpstrFileTitle', w.LPWSTR), ('nMaxFileTitle', w.DWORD),
            ('lpstrInitialDir', w.LPCWSTR), ('lpstrTitle', w.LPCWSTR),
            ('Flags', w.DWORD), ('nFileOffset', w.WORD), ('nFileExtension', w.WORD),
            ('lpstrDefExt', w.LPCWSTR), ('lCustData', w.LPARAM),
            ('lpfnHook', c.c_void_p), ('lpTemplateName', w.LPCWSTR),
            ('pvReserved', c.c_void_p), ('dwReserved', w.DWORD), ('FlagsEx', w.DWORD),
        ]

    user = c.WinDLL('user32')
    user.GetForegroundWindow.restype = w.HWND
    user.GetWindowTextW.argtypes = (w.HWND, w.LPWSTR, c.c_int)
    dialog = c.WinDLL('comdlg32')
    dialog.GetOpenFileNameW.argtypes = (c.POINTER(OpenFileName),)
    dialog.GetOpenFileNameW.restype = w.BOOL
    dialog.CommDlgExtendedError.restype = w.DWORD

    root.mkdir(parents=True, exist_ok=True)
    name = c.create_unicode_buffer(32768)
    # Include the directory in the file buffer so Windows starts in the
    # recipe library even if another program used a different last folder.
    name.value = str(root / ('*' + SUFFIX))
    spec = OpenFileName()
    spec.lStructSize = c.sizeof(spec)
    owner = user.GetForegroundWindow()
    title = c.create_unicode_buffer(512)
    if owner and user.GetWindowTextW(owner, title, len(title)):
        if title.value.startswith('CVD Control | Development copy |'):
            spec.hwndOwner = owner
    spec.lpstrTitle = 'Load CVD recipe'
    spec.lpstrFilter = f'CVD recipes (*{SUFFIX})\0*{SUFFIX}\0\0'
    spec.nFilterIndex = 1
    spec.lpstrFile = c.cast(name, w.LPWSTR)
    spec.nMaxFile = len(name)
    # Explorer view, existing path/file, no read-only checkbox, no changes
    # to the process directory, no recent-file entry and no multi-selection.
    spec.Flags = 0x80000 | 0x800 | 0x1000 | 0x4 | 0x8 | 0x2000000
    if dialog.GetOpenFileNameW(c.byref(spec)):
        return Path(name.value)
    error = dialog.CommDlgExtendedError()
    if error:
        raise OSError(f'Windows could not open the recipe picker (0x{error:X}).')
    return None

def safe_name(value):
    if not isinstance(value,str):raise ValueError('Recipe name must be text.')
    name=value.strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _-]{0,63}',name):
        raise ValueError('Recipe name: use 1-64 letters, numbers, spaces, underscores or hyphens; start with a letter or number.')
    if name.upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:
        raise ValueError('That recipe name is reserved by Windows; choose another name.')
    return name

def validate(values):
    if len(values)==55:values=list(values)+[0.,0.]  # Legacy recipe: dwell holdback disabled.
    if len(values)!=57:raise ValueError('Recipe must contain both zone recipes, MFC request and two dwell tolerances.')
    # The LabVIEW wire format uses numeric strings. JSON types are checked
    # before this conversion so false can never turn into an immediate step.
    if any(type(v) not in (int,float,str) for v in values):
        raise ValueError('Recipe values must be numbers.')
    try:out=[float(v) for v in values]
    except OverflowError as exc:raise ValueError('Recipe value is too large.') from exc
    if not all(math.isfinite(x) for x in out):raise ValueError('Recipe values must be finite numbers.')
    for base,zone in [(0,'Left'),(27,'Right')]:
        targets=out[base:base+8];ramps=out[base+8:base+16];dwells=out[base+16:base+24]
        end,units,active=out[base+24:base+27]
        if any(abs(x)>3.4e38 for x in targets):raise ValueError(zone+' target exceeds the existing controller numeric range.')
        if any(not 0 <= x <= PREVIEW_RAMP_MAX for x in ramps):
            raise ValueError(f'{zone} ramp must be between 0 and {PREVIEW_RAMP_MAX} C/min for preview.')
        if any(not 0<=x<=5999 for x in dwells):raise ValueError(zone+' dwell must be between 0 and 5999 minutes.')
        if end not in (1,2,3):raise ValueError(zone+' end action must be DWEL (1), SP2 (2), or RES (3).')
        if units not in (0,1):raise ValueError(zone+' dwell resolution must be HOUR (0) or MIN (1).')
        # A device readback can carry either resolution. Dwell values already use minutes.
        out[base+25]=1.0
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

def _json_number(value, field, *, integer=False):
    # bool is a subclass of int. Exact type checks keep JSON booleans, nulls
    # and strings out of both integer fields and continuous quantities.
    if integer:
        if type(value) is not int:
            raise ValueError(f'{field} must be an integer.')
    elif type(value) not in (int, float):
        raise ValueError(f'{field} must be a number.')
    return value


def unpack(data):
    if (not isinstance(data,dict) or data.get('format')!='cvd_furnace_recipe'
            or type(data.get('schemaVersion')) is not int or data['schemaVersion'] not in (1,2)):
        raise ValueError('Unsupported recipe file format or schema version.')
    if data.get('units')!=UNITS:raise ValueError('Recipe units do not match this control panel.')
    name=safe_name(data.get('name'));values=[];tolerances=[]
    if not isinstance(data.get('zones'),dict):raise ValueError('Recipe must include both zones.')
    for key in ['left','right']:
        z=data['zones'].get(key)
        if not isinstance(z,dict):raise ValueError(f'Missing or invalid {key} zone.')
        for field in ['targetsC','rampsCPerMin','dwellsMin']:
            v=z.get(field)
            if not isinstance(v,list) or len(v)!=8:raise ValueError('Each zone must contain eight targets, ramps, and dwells.')
            values.extend(_json_number(n, f'{key} {field} stage {i}') for i,n in enumerate(v,1))
        values.extend([_json_number(z.get('endType'), f'{key} endType', integer=True), 1,
                       _json_number(z.get('activeStages'), f'{key} activeStages', integer=True)])
        tolerances.append(_json_number(z.get('holdbackC'), f'{key} holdbackC')
                          if data['schemaVersion']==2 else 0.)
    values.append(_json_number(data.get('requestedFlowSccm'), 'requestedFlowSccm'))
    values.extend(tolerances)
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
        message = _ramp_notice(values) or 'Review settings, Apply each zone, then Run. Flow requires Apply flow.'
        return loaded, path, values, 'Loaded ' + loaded + '. ' + message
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
        message = _ramp_notice(values) or f'Folder {self.root}. Existing versions are kept in history.'
        return name, path, values, 'Saved ' + name + '. ' + message

def process_request(raw, library, picker=choose_recipe):
    """Process one worker request, with no implicit reload on cancellation."""
    try:
        if len(raw)>65536:raise ValueError('Recipe request is too large.')
        fields=raw.decode('utf-8').splitlines()
        if len(fields) not in (58,60):raise ValueError('Invalid recipe request; expected 55 or 57 values.')
        action,name=fields[:2]
        if action=='save':name,path,values,message=library.save(name,fields[3:])
        elif action=='load':
            selected=picker(library.root)
            if not selected:
                return '\t'.join(['CANCEL','','','Load cancelled. Recipe unchanged.']+['0']*57).encode('utf-8')
            name,path,values,message=library.load('',selected)
        else:raise ValueError('Unknown recipe operation.')
        result=['OK',name,str(path),message]+[format(x,'.17g') for x in values]
    except Exception as e:
        result=['ERROR','','','Recipe file error: '+str(e)]+['0']*57
    result=[s.replace('\t',' ').replace('\r',' ').replace('\n',' ') for s in result]
    return '\t'.join(result).encode('utf-8')

def main():
    reply=process_request(sys.stdin.buffer.read(65537),Library())
    sys.stdout.buffer.write(reply)
    sys.stdout.buffer.flush()

if __name__=='__main__':main()

"""Read-only USB-6008 AI0/AI4 differential feedback publisher.

Bindings match the installed NI NIDAQmx.h. This module exposes no DAQ write API.
The existing LabVIEW AO backend remains unchanged. Run with --samples for a
bounded check, or use Start-MFC-Feedback.ps1 for continuous monitoring.
"""
import argparse, ctypes as C, json, math, os, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'runtime'

class InputReader:
    def __init__(self):
        self.dll=C.WinDLL('nicaiu.dll')
        self.task=C.c_void_p()
        signatures={
            'DAQmxCreateTask':[C.c_char_p,C.POINTER(C.c_void_p)],
            'DAQmxCreateAIVoltageChan':[C.c_void_p,C.c_char_p,C.c_char_p,C.c_int32,C.c_double,C.c_double,C.c_int32,C.c_char_p],
            'DAQmxReadAnalogScalarF64':[C.c_void_p,C.c_double,C.POINTER(C.c_double),C.POINTER(C.c_uint32)],
            'DAQmxClearTask':[C.c_void_p],
            'DAQmxGetDevProductType':[C.c_char_p,C.c_char_p,C.c_uint32],
            'DAQmxGetExtendedErrorInfo':[C.c_char_p,C.c_uint32],
        }
        for name,args in signatures.items():
            f=getattr(self.dll,name);f.argtypes=args;f.restype=C.c_int32
    def check(self,code):
        if code<0:
            b=C.create_string_buffer(4096);self.dll.DAQmxGetExtendedErrorInfo(b,len(b))
            e=RuntimeError(b.value.decode(errors='replace'));e.code=code;raise e
        return code
    def open(self):
        b=C.create_string_buffer(256)
        self.check(self.dll.DAQmxGetDevProductType(b'Dev1',b,len(b)))
        self.model=b.value.decode()
        if '6008' not in self.model:raise RuntimeError('Dev1 is not the verified USB-6008: '+self.model)
        self.check(self.dll.DAQmxCreateTask(b'CVD_MFC_AI_feedback',C.byref(self.task)))
        # DAQmx_Val_Diff=10106, DAQmx_Val_Volts=10348, from installed header.
        self.check(self.dll.DAQmxCreateAIVoltageChan(self.task,b'Dev1/ai0',b'MFC_flow_monitor',10106,-10.,10.,10348,None))
    def read(self):
        v=C.c_double()
        # DAQmx Read auto-start applies only to this newly created AI task.
        code=self.check(self.dll.DAQmxReadAnalogScalarF64(self.task,0.5,C.byref(v),None))
        return v.value,code
    def close(self):
        if self.task.value:self.dll.DAQmxClearTask(self.task);self.task=C.c_void_p()

def publish(path,volts,code,sequence):
    # NI epoch makes freshness checks native in LabVIEW. One complete atomic row.
    stamp=time.time()+2082844800
    tmp=path.with_suffix('.tmp')
    tmp.write_text(f'{volts:.17g}\t{stamp:.17g}\t{code}\t{sequence}\n',encoding='ascii')
    for _ in range(20):
        try:os.replace(tmp,path);return
        except PermissionError:time.sleep(.01)
    raise RuntimeError('Feedback snapshot is locked')

def main():
    p=argparse.ArgumentParser();p.add_argument('--samples',type=int,default=0)
    p.add_argument('--interval',type=float,default=.2);a=p.parse_args()
    DATA.mkdir(exist_ok=True);stop=DATA/'stop-feedback';stop.unlink(missing_ok=True)
    path=DATA/'mfc-feedback.tsv';report=DATA/'mfc-feedback-status.json'
    reader=InputReader();rows=[];code=0
    try:
        reader.open()
        i=0
        while not stop.exists() and (not a.samples or i<a.samples):
            volts,code=reader.read();i+=1;publish(path,volts,code,i)
            row={'unix_time':time.time(),'voltage_V':volts,'flow_sccm':volts*100,'daqmx_code':code,'sequence':i}
            rows.append(row);rows=rows[-100:]
            report.write_text(json.dumps({'pid':os.getpid(),'channel':'Dev1/ai0','configuration':'Differential AI0/AI4','model':reader.model,'read_only':True,'samples':rows},indent=2))
            if a.samples:print(json.dumps(row),flush=True)
            time.sleep(max(.05,a.interval))
    except Exception as e:
        code=getattr(e,'code',-1);publish(path,float('nan'),code,0)
        report.write_text(json.dumps({'pid':os.getpid(),'read_only':True,'daqmx_code':code,'error':str(e)},indent=2))
        print(str(e),flush=True);return 1
    finally:
        reader.close()
    return 0

if __name__=='__main__':raise SystemExit(main())

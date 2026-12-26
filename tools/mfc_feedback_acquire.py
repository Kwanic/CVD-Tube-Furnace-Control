"""Read-only USB-6008 AI0/AI4 and optional differential pressure publisher.

Bindings match the installed NI NIDAQmx.h. This module exposes no DAQ write API.
The existing LabVIEW AO backend remains unchanged. Run with --samples for a
bounded check, or use Start-MFC-Feedback.ps1 for continuous monitoring.
"""
import argparse, ctypes as C, json, os, sys, time
from pathlib import Path

# This entry point runs via python -I, so import only from its own tools directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import usb6008_config as cfg

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'runtime'

class InputReader:
    def __init__(self, dll=None):
        self.dll=C.WinDLL('nicaiu.dll') if dll is None else dll
        self.task=C.c_void_p()
        self.pressure=None
        signatures={
            'DAQmxCreateTask':[C.c_char_p,C.POINTER(C.c_void_p)],
            'DAQmxCreateAIVoltageChan':[C.c_void_p,C.c_char_p,C.c_char_p,C.c_int32,C.c_double,C.c_double,C.c_int32,C.c_char_p],
            'DAQmxReadAnalogScalarF64':[C.c_void_p,C.c_double,C.POINTER(C.c_double),C.POINTER(C.c_uint32)],
            'DAQmxReadAnalogF64':[C.c_void_p,C.c_int32,C.c_double,C.c_uint32,C.POINTER(C.c_double),C.c_uint32,C.POINTER(C.c_int32),C.POINTER(C.c_uint32)],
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
    def open(self,pressure=None):
        b=C.create_string_buffer(256)
        self.check(self.dll.DAQmxGetDevProductType(b'Dev1',b,len(b)))
        self.model=b.value.decode()
        if '6008' not in self.model:raise RuntimeError('Dev1 is not the verified USB-6008: '+self.model)
        if pressure is not None:
            cfg.verify_device(self.dll,pressure.serial)
        self.check(self.dll.DAQmxCreateTask(b'CVD_MFC_AI_feedback',C.byref(self.task)))
        # DAQmx_Val_Diff=10106, DAQmx_Val_Volts=10348, from installed header.
        self.check(self.dll.DAQmxCreateAIVoltageChan(self.task,b'Dev1/ai0',b'MFC_flow_monitor',10106,-10.,10.,10348,None))
        if pressure is not None:
            self.check(self.dll.DAQmxCreateAIVoltageChan(self.task,pressure.channel.encode('ascii'),
                       b'pressure_monitor',cfg.DIFF,-10.,10.,cfg.VOLTS,None))
        self.pressure=pressure
    def read(self):
        if self.pressure is not None:
            # One scan, in channel creation order. The two AI channels share one task.
            values=(C.c_double*2)()
            count=C.c_int32()
            code=self.check(self.dll.DAQmxReadAnalogF64(self.task,1,0.5,0,values,2,C.byref(count),None))
            if count.value!=1:
                raise RuntimeError('Incomplete DAQmx scan')
            return values[0],code,values[1]
        v=C.c_double()
        # DAQmx Read auto-start applies only to this newly created AI task.
        code=self.check(self.dll.DAQmxReadAnalogScalarF64(self.task,0.5,C.byref(v),None))
        return v.value,code,None
    def close(self):
        if self.task.value:self.dll.DAQmxClearTask(self.task);self.task=C.c_void_p()
        self.pressure=None

def atomic_publish(path,row):
    tmp=path.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(row,encoding='ascii')
    for _ in range(20):
        try:os.replace(tmp,path);return
        except PermissionError:time.sleep(.01)
    raise RuntimeError('Feedback snapshot is locked')

def publish(path,volts,code,sequence):
    # NI epoch makes freshness checks native in LabVIEW. Preserve the MFC format.
    stamp=time.time()+2082844800
    atomic_publish(path,f'{volts:.17g}\t{stamp:.17g}\t{code}\t{sequence}\n')

def pressure_row(sensor,volts,code,sequence,stamp):
    units=sensor.units if sensor else 'unconfigured'
    value=float('nan')
    if code>=0:
        if sensor is None:
            raise ValueError('No sensor configuration')
        try:value=sensor.convert(volts)
        except ValueError:code=cfg.OUT_OF_RANGE
    return f'{value:.7g}\t{stamp:.17g}\t{code}\t{sequence}\t{units}'

def publish_pressure(sensor,volts,code,sequence,stamp):
    row=pressure_row(sensor,volts,code,sequence,stamp)
    try:
        atomic_publish(DATA/'pressure-feedback.tsv',row)
        return row
    except (OSError,RuntimeError) as exc:
        # A locked pressure file must not interrupt the existing MFC read loop.
        return 'Pressure snapshot unavailable: '+str(exc)

def open_channels(reader):
    try:sensor=cfg.pressure_settings()
    except cfg.NotConfigured as exc:
        sensor,code,reason=None,cfg.DISABLED,str(exc)
    except (ValueError,OverflowError,OSError) as exc:
        sensor,code,reason=None,cfg.CONFIG_ERROR,str(exc)
    if sensor is not None:
        try:
            reader.open(sensor)
            return sensor,0,''
        except Exception as exc:
            reader.close()
            sensor,code,reason=None,getattr(exc,'code',cfg.CONFIG_ERROR),str(exc)
    reader.open()
    return sensor,code,reason

def main():
    p=argparse.ArgumentParser();p.add_argument('--samples',type=int,default=0)
    p.add_argument('--interval',type=float,default=.2);a=p.parse_args()
    DATA.mkdir(exist_ok=True);stop=DATA/'stop-feedback';stop.unlink(missing_ok=True)
    path=DATA/'mfc-feedback.tsv';report=DATA/'mfc-feedback-status.json'
    reader=None;rows=[];code=0;sensor=None
    try:
        reader=InputReader()
        sensor,pressure_code,reason=open_channels(reader)
        i=0
        while not stop.exists() and (not a.samples or i<a.samples):
            try:
                volts,code,sensor_v=reader.read()
            except Exception as exc:
                if sensor is None:raise
                # Fall back to the original single MFC task if a shared scan fails.
                sensor,pressure_code,reason=None,getattr(exc,'code',cfg.CONFIG_ERROR),str(exc)
                reader.close()
                reader.open()
                volts,code,sensor_v=reader.read()
            stamp=time.time()+2082844800
            i+=1;publish(path,volts,code,i)
            pressure=publish_pressure(sensor,sensor_v,code if sensor else pressure_code,i,stamp)
            row={'unix_time':time.time(),'voltage_V':volts,'flow_sccm':volts*100,'daqmx_code':code,'sequence':i}
            rows.append(row);rows=rows[-100:]
            report.write_text(json.dumps({'pid':os.getpid(),'channel':'Dev1/ai0','configuration':'Differential AI0/AI4','model':reader.model,'read_only':True,'samples':rows,
                'pressure':{'channel':sensor.channel if sensor else None,'snapshot':pressure,'reason':reason}},indent=2))
            if a.samples:print(json.dumps(row),flush=True)
            time.sleep(max(.05,a.interval))
    except Exception as e:
        code=getattr(e,'code',-1)
        publish_pressure(sensor,None,code,0,time.time()+2082844800)
        publish(path,float('nan'),code,0)
        report.write_text(json.dumps({'pid':os.getpid(),'read_only':True,'daqmx_code':code,'error':str(e)},indent=2))
        print(str(e),flush=True);return 1
    finally:
        if reader is not None:reader.close()
        if stop.exists():
            publish_pressure(sensor,None,cfg.STOPPED,0,time.time()+2082844800)
    return 0

if __name__=='__main__':raise SystemExit(main())

"""Windows Job Object hard memory cap plus process-level wall/RSS monitoring."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter,sleep
import json

import psutil

ROOT=Path(__file__).resolve().parents[2]

if os.name=="nt":
    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_=[("PerProcessUserTimeLimit",ctypes.c_int64),("PerJobUserTimeLimit",ctypes.c_int64),
                  ("LimitFlags",wintypes.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),
                  ("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",wintypes.DWORD),
                  ("Affinity",ctypes.c_size_t),("PriorityClass",wintypes.DWORD),
                  ("SchedulingClass",wintypes.DWORD)]
    class IO_COUNTERS(ctypes.Structure):
        _fields_=[(name,ctypes.c_uint64) for name in
                  ("ReadOperationCount","WriteOperationCount","OtherOperationCount",
                   "ReadTransferCount","WriteTransferCount","OtherTransferCount")]
    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_=[("BasicLimitInformation",JOBOBJECT_BASIC_LIMIT_INFORMATION),
                  ("IoInfo",IO_COUNTERS),("ProcessMemoryLimit",ctypes.c_size_t),
                  ("JobMemoryLimit",ctypes.c_size_t),("PeakProcessMemoryUsed",ctypes.c_size_t),
                  ("PeakJobMemoryUsed",ctypes.c_size_t)]


def job_for(process,memory_bytes):
    if os.name!="nt":raise RuntimeError("This experiment's hard memory cap is implemented for Windows only")
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateJobObjectW.argtypes=[ctypes.c_void_p,wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype=wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
    kernel.SetInformationJobObject.restype=wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes=[wintypes.HANDLE,wintypes.HANDLE]
    kernel.AssignProcessToJobObject.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.CreateJobObjectW(None,None)
    if not handle:raise OSError(ctypes.get_last_error(),"CreateJobObjectW")
    info=JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags=0x100|0x2000 # PROCESS_MEMORY; KILL_ON_JOB_CLOSE
    info.ProcessMemoryLimit=memory_bytes
    if not kernel.SetInformationJobObject(handle,9,ctypes.byref(info),ctypes.sizeof(info)):
        error=ctypes.get_last_error();kernel.CloseHandle(handle);raise OSError(error,"SetInformationJobObject")
    if not kernel.AssignProcessToJobObject(handle,wintypes.HANDLE(int(process._handle))):
        error=ctypes.get_last_error();kernel.CloseHandle(handle);raise OSError(error,"AssignProcessToJobObject")
    return kernel,handle


def run(payload,time_limit_seconds=30.0,memory_limit_bytes=1<<30):
    """Run one worker; return its compact result with externally measured limits."""
    encoded=json.dumps(payload).encode()
    start=perf_counter()
    process=subprocess.Popen([sys.executable,"-m","scripts.boxoban_tos.worker"],
                             cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        kernel,job=job_for(process,memory_limit_bytes)
    except Exception:
        process.kill();process.wait();raise
    peak=0;external_status=None
    try:
        process.stdin.write(encoded);process.stdin.close();process.stdin=None
        monitor=psutil.Process(process.pid)
        while process.poll() is None:
            elapsed=perf_counter()-start
            if elapsed>time_limit_seconds:
                external_status="TIME_LIMIT";process.kill();break
            try:
                peak=max(peak,monitor.memory_info().rss)
            except psutil.NoSuchProcess:break
            sleep(0.01)
        out,err=process.communicate()
        elapsed=perf_counter()-start
        if external_status:
            result={"status":external_status}
        elif process.returncode!=0:
            result={"status":"MEMORY_LIMIT" if peak>=memory_limit_bytes*0.8 else "COMPONENT_ERROR",
                    "worker_exit_code":process.returncode,"worker_stderr":err.decode(errors="replace")[:500]}
        else:
            try:result=json.loads(out)
            except Exception:result={"status":"COMPONENT_ERROR","worker_stdout":out.decode(errors="replace")[:500]}
        result.update(worker_wall_seconds=elapsed,peak_worker_rss_bytes=peak,
                      memory_cap_bytes=memory_limit_bytes,time_cap_seconds=time_limit_seconds)
        return result
    finally:
        kernel.CloseHandle(job)

"""A single per-user Windows generic credential for MechCAD's local Flash client."""
import ctypes as ct
from ctypes import wintypes as wt

TARGET = 'MechCAD/DeepSeek/Flash'
GENERIC = 1
LOCAL_MACHINE = 2  # Current user, persisted across logons on this machine.
NOT_FOUND = 1168


class Credential(ct.Structure):
    _fields_ = [
        ('Flags', wt.DWORD), ('Type', wt.DWORD), ('TargetName', wt.LPWSTR),
        ('Comment', wt.LPWSTR), ('LastWritten', wt.FILETIME),
        ('CredentialBlobSize', wt.DWORD), ('CredentialBlob', ct.c_void_p),
        ('Persist', wt.DWORD), ('AttributeCount', wt.DWORD),
        ('Attributes', ct.c_void_p), ('TargetAlias', wt.LPWSTR), ('UserName', wt.LPWSTR)
    ]


Pointer = ct.POINTER(Credential)
api = ct.WinDLL('Advapi32.dll', use_last_error=True)
api.CredReadW.argtypes = (wt.LPCWSTR, wt.DWORD, wt.DWORD, ct.POINTER(Pointer))
api.CredWriteW.argtypes = (Pointer, wt.DWORD)
api.CredDeleteW.argtypes = (wt.LPCWSTR, wt.DWORD, wt.DWORD)
api.CredFree.argtypes = (ct.c_void_p,)
api.CredFree.restype = None


def read():
    entry = Pointer()
    if not api.CredReadW(TARGET, GENERIC, 0, ct.byref(entry)):
        if ct.get_last_error() == NOT_FOUND:
            return ''
        raise ValueError('无法读取 Windows 凭据，请检查当前登录账户。')
    try:
        record = entry.contents
        if not record.CredentialBlob or not 0 < record.CredentialBlobSize <= 1024:
            raise ValueError('凭据格式异常，请重新保存。')
        try:
            return ct.string_at(record.CredentialBlob, record.CredentialBlobSize).decode('ascii')
        except UnicodeError:
            raise ValueError('凭据编码异常，请重新保存。') from None
    finally:
        api.CredFree(entry)


def save(key):
    if not isinstance(key,str) or not 1 <= len(key) <= 1024 or not key.isascii() or not key.isprintable() or ' ' in key:
        raise ValueError('请粘贴完整的 API Key，不要包含空格或换行。')
    blob = ct.create_string_buffer(key.encode('ascii'))
    record = Credential(Type=GENERIC, TargetName=TARGET, UserName='DeepSeek Flash',
                        CredentialBlob=ct.addressof(blob), CredentialBlobSize=len(key),
                        Persist=LOCAL_MACHINE)
    try:
        if not api.CredWriteW(ct.byref(record), 0):
            raise ValueError('Windows 凭据保存失败，请检查当前登录账户。')
    finally:
        ct.memset(blob, 0, ct.sizeof(blob))


def delete():
    if not api.CredDeleteW(TARGET, GENERIC, 0) and ct.get_last_error() != NOT_FOUND:
        raise ValueError('Windows 凭据删除失败，请重试。')

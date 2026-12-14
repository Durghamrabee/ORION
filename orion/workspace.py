"""Read-only flat workspace, explicitly selected by a trusted local operator."""
import os
import re
import stat
from pathlib import Path
from .contracts import PAGE_LIMIT

MAX_BYTES=16384
SCAN_LIMIT=2000
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,119}\Z")
EXTENSIONS=frozenset({".txt",".md",".csv"})
RESERVED=frozenset({"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))})


DOCUMENT_NAME = re.compile(r"[\w][\w .()-]{0,119}\Z")
DOCUMENT_TYPES = EXTENSIONS | {".pdf", ".docx", ".xlsx"}


def valid_name(name, *, document=False):
    matcher = DOCUMENT_NAME if document else NAME
    extensions = DOCUMENT_TYPES if document else EXTENSIONS
    return (isinstance(name,str) and matcher.fullmatch(name) is not None and
            Path(name).suffix.casefold() in extensions and
            name.split(".",1)[0].rstrip(" ").upper() not in RESERVED and
            not name.endswith((" ",".")))


def plain_file(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink==1 and
            not getattr(info,"st_file_attributes",0)&0x400)


class Workspace:
    def __init__(self,path):
        raw=Path(path).expanduser()
        if not raw.is_absolute():
            raise ValueError("Workspace must be an absolute path")
        info=raw.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
            raise ValueError("Workspace must be a real directory")
        self.root=raw.resolve(strict=True)

    def _path(self,name, *, document=False):
        if not valid_name(name, document=document):
            raise ValueError("Unsupported filename")
        path=self.root/name
        info=path.lstat()
        if not plain_file(info):
            raise ValueError("Only regular, single-link files are supported")
        return path,info

    def listing(self,offset=0, *, documents=False):
        names=[]
        with os.scandir(self.root) as entries:
            for i,entry in enumerate(entries):
                if i>=SCAN_LIMIT:
                    raise ValueError("Workspace scan limit exceeded")
                if valid_name(entry.name, document=documents) and plain_file(Path(entry.path).lstat()):
                    names.append(entry.name)
        names.sort(key=lambda n:(n.casefold(),n))
        return names if documents else names[offset:offset+PAGE_LIMIT+1]

    def info(self,name):
        _,info=self._path(name)
        return info.st_size

    def read_bytes(self,name, *, document=False):
        limit = 8*1024*1024 if document else MAX_BYTES
        path,before=self._path(name,document=document)
        flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)|getattr(os,"O_BINARY",0)
        fd=os.open(path,flags)
        with os.fdopen(fd,"rb") as stream:
            after=os.fstat(stream.fileno())
            if not plain_file(after) or not os.path.samestat(before,after):
                raise ValueError("File changed during open")
            if after.st_size>limit:
                raise ValueError("File exceeds read limit")
            raw=stream.read(limit+1)
        if len(raw)>limit:
            raise ValueError("File exceeds read limit")
        return raw

    def read(self,name):
        text=self.read_bytes(name).decode("utf-8")
        if "\x00" in text:
            raise ValueError("Binary content")
        return text

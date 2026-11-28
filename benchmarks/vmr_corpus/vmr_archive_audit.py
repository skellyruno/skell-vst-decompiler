"""Read-only segmented ZIP and PE metadata audit. No module extraction/execution."""
import argparse
import bisect
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import struct
import zipfile


class Segments(io.RawIOBase):
    """Seekable concatenation of verified files, without copying the archive."""
    def __init__(self, paths):
        self.handles=[]
        self.ends=[0]
        self.pos=0
        try:
            for p in paths:
                f=Path(p).open('rb');self.handles.append(f)
                self.ends.append(self.ends[-1]+f.seek(0,2))
        except BaseException:
            self.close();raise
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, offset, whence=0):
        start={0:0,1:self.pos,2:self.ends[-1]}.get(whence)
        if start is None or start+offset<0: raise ValueError('invalid seek')
        self.pos=start+offset;return self.pos
    def readinto(self, b):
        if self.closed: raise ValueError('closed stream')
        if self.pos>=self.ends[-1]: return 0
        view=memoryview(b);total=0
        while total<len(view) and self.pos<self.ends[-1]:
            i=bisect.bisect_right(self.ends,self.pos)-1
            f=self.handles[i];f.seek(self.pos-self.ends[i]);n=min(len(view)-total,self.ends[i+1]-self.pos)
            got=f.readinto(view[total:total+n])
            if got!=n:raise ValueError('part changed during read')
            self.pos+=got;total+=got
        return total
    def close(self):
        for f in self.handles:f.close()
        super().close()


def fingerprint(paths, manifest):
    """Verify every declared segment and the concatenation before ZIP parsing."""
    if len(paths)!=len(manifest['parts']): raise ValueError('segment count mismatch')
    aggregate=hashlib.sha256();rows=[]
    for path,expected in zip(paths,manifest['parts']):
        p=Path(path)
        if p.is_symlink() or not p.is_file() or p.stat().st_size!=expected['size_bytes']:
            raise ValueError('segment size/path mismatch')
        h=hashlib.sha256()
        with p.open('rb') as f:
            for block in iter(lambda:f.read(1<<20),b''):
                h.update(block);aggregate.update(block)
        sha=h.hexdigest()
        if sha!=expected['sha256']:raise ValueError('segment digest mismatch')
        rows.append({'name':expected['file'],'bytes':p.stat().st_size,'sha256':sha})
    if sum(r['bytes'] for r in rows)!=manifest['original_size_bytes'] or aggregate.hexdigest()!=manifest['original_sha256']:
        raise ValueError('archive digest mismatch')
    return rows,aggregate.hexdigest()


def pe_metadata(data):
    """Bounded PE32/PE32+ header and ordinary export/exception directory census."""
    def u(fmt, off):
        if off<0 or off+struct.calcsize(fmt)>len(data): raise ValueError('truncated PE')
        return struct.unpack_from(fmt,data,off)
    if data[:2]!=b'MZ':raise ValueError('not MZ')
    pe,=u('<I',0x3c)
    if data[pe:pe+4]!=b'PE\0\0':raise ValueError('not PE')
    machine,nsec,stamp,_,_,osize,flags=u('<HHIIIHH',pe+4)
    if not 1<=nsec<=96:raise ValueError('invalid section count')
    opt=pe+24;magic,=u('<H',opt)
    if magic not in (0x10b,0x20b):raise ValueError('invalid optional header')
    dbase=112 if magic==0x20b else 96
    if osize<dbase or opt+osize+nsec*40>len(data):raise ValueError('truncated optional/section header')
    directory_count,=u('<I',opt+dbase-4)
    if directory_count>(osize-dbase)//8:raise ValueError('truncated directories')
    image_size,headers=u('<II',opt+56)
    entry,=u('<I',opt+16)
    secs=[]
    for i in range(nsec):
        start=opt+osize+40*i;name=data[start:start+8].rstrip(b'\0').decode('ascii','replace')
        virtual_size,va,raw_size,raw=u('<IIII',start+8);characteristics,=u('<I',start+36)
        if raw_size and (raw>len(data) or raw_size>len(data)-raw):raise ValueError('section raw extent outside file')
        secs.append((name,virtual_size,va,raw_size,raw,characteristics))
    def directory(i):return u('<II',opt+dbase+8*i) if i<directory_count else (0,0)
    def offset(rva,size):
        if rva<headers and rva+size<=min(headers,len(data)):return rva
        matches=[raw+rva-va for _,vs,va,rs,raw,_ in secs if va<=rva and rva-va+size<=rs and rva-va+size<=max(vs,rs)]
        if len(matches)!=1:raise ValueError('unmapped/ambiguous directory')
        return matches[0]
    er,es=directory(0);named_exports=0
    if er and es:
        if es<40:raise ValueError('short export directory')
        off=offset(er,40);named_exports,=u('<I',off+24)
        if named_exports>100000:raise ValueError('excessive named exports')
    xr,xs=directory(3)
    unwind_count=None;exception_mapped=False
    if xr and xs:
        offset(xr,xs);exception_mapped=True
        if machine==0x8664 and magic==0x20b:
            if xs%12:raise ValueError('misaligned x64 exception directory')
            unwind_count=xs//12
    return {'machine':f'0x{machine:04x}','format':'PE32+' if magic==0x20b else 'PE32','dll':bool(flags&0x2000),'sections':nsec,'executable_sections':sum(bool(c&0x20000000) for _,_,_,_,_,c in secs),'named_exports':named_exports,'exception_directory_mapped':exception_mapped,'unwind_records_raw':unwind_count,'entry_in_executable_section':any(va<=entry<va+max(vs,rs) and c&0x20000000 for _,vs,va,rs,_,c in secs),'image_size':image_size}


def audit(manifest_path, paths):
    p=Path(manifest_path);raw=p.read_bytes();manifest=json.loads(raw)
    parts,sha=fingerprint(paths,manifest)
    wanted=[s for s in manifest['candidate_module_paths'] if '/Contents/x64/' in s and s.endswith('.epl')]
    if len(wanted)!=31 or len(set(wanted))!=31:raise ValueError('invalid engine list')
    rows=[];module_ids=set()
    with io.BufferedReader(Segments(paths)) as stream, zipfile.ZipFile(stream) as z:
        names=z.namelist()
        if len(names)!=manifest['zip_entry_count'] or len(set(names))!=len(names):raise ValueError('ZIP entry count or duplicate name mismatch')
        actual=[s for s in names if '/Contents/x64/' in s and s.endswith('.epl')]
        if set(actual)!=set(wanted):raise ValueError('engine manifest mismatch')
        for name in sorted(actual):
            if PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts:raise ValueError('unsafe engine name')
            info=z.getinfo(name)
            if not 0<info.file_size<=128*1024*1024 or info.flag_bits&1:raise ValueError('invalid or encrypted module')
            data=z.read(info)  # zipfile checks CRC; no extraction to disk
            if len(data)!=info.file_size:raise ValueError('short module')
            module_name=PurePosixPath(name).name
            descriptor_name=str(PurePosixPath(name).parent.parent/'Resources'/'moduleInfo.json')
            descriptor_info=z.getinfo(descriptor_name)
            if not 0<descriptor_info.file_size<=65536 or descriptor_info.flag_bits&1:raise ValueError('invalid descriptor')
            descriptor_raw=z.read(descriptor_info);descriptor=json.loads(descriptor_raw)
            mid=descriptor['ModuleId'];version=descriptor['Version'];categories=descriptor['EplCategoriesShort'];aliases=descriptor['PluginNames']
            if (not isinstance(mid,str) or not mid or mid in module_ids or descriptor['FileName']+'.epl'!=module_name
                or not isinstance(version,str) or not version or not isinstance(categories,list) or not all(isinstance(c,str) for c in categories)
                or not isinstance(aliases,list) or not aliases or not all(isinstance(a,str) for a in aliases)):
                raise ValueError('inconsistent module descriptor')
            module_ids.add(mid)
            rows.append({'name':module_name,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'crc32':f'{info.CRC:08x}',**pe_metadata(data),
                'descriptor_sha256':hashlib.sha256(descriptor_raw).hexdigest(),'module_id_sha256':hashlib.sha256(mid.encode('utf-8')).hexdigest(),
                'descriptor_version':version,'category_labels':categories,'declared_alias_count':len(aliases)})
    # Recheck segment content after ZIP parsing, not just timestamps.
    after,after_sha=fingerprint(paths,manifest)
    if after!=parts or after_sha!=sha:raise ValueError('archive changed')
    return {'scope':'Fresh local read-only module identity, CRC and bounded PE header census. No execution, disassembly, source recovery or runtime mapping.','manifest_sha256':hashlib.sha256(raw).hexdigest(),'archive_sha256':sha,'archive_bytes':manifest['original_size_bytes'],'parts':parts,'zip_entries':len(names),'engine_count':len(rows),'descriptor_count':len(module_ids),'rows':rows}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest');p.add_argument('parts',nargs='+');p.add_argument('--output',required=True);a=p.parse_args();r=audit(a.manifest,a.parts)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,allow_nan=False);f.write('\n')
    print('verified parts',len(r['parts']),'archive bytes',r['archive_bytes'],'entries',r['zip_entries'],'engines',r['engine_count'])

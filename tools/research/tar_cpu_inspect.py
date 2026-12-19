#!/usr/bin/env python3
"""Record bounded KbTarModel host evidence from a local decrypted Majin ELF.

Addresses below identify the examined disc build. This is not a general-purpose
PPU decompiler, and unrelated builds are rejected by instruction checks.
The original executable and decryption keys are never included in the report.
"""
from __future__ import annotations
import argparse,hashlib,json,struct
from pathlib import Path


class ElfMemory:
    def __init__(self,data: bytes):
        if data[:6] != b'\x7fELF\x02\x02':
            raise ValueError('requires a decrypted big-endian ELF64 executable')
        self.data=data
        self.entry=struct.unpack_from('>Q',data,24)[0]
        table=struct.unpack_from('>Q',data,32)[0]
        stride,count=struct.unpack_from('>HH',data,54)
        self.segments=[]
        for i in range(count):
            kind,flags,offset,address,physical,size,memory,align=struct.unpack_from('>II6Q',data,table+i*stride)
            if kind==1 and size:self.segments.append((address,offset,size))

    def read(self,address,size=4):
        for base,offset,length in self.segments:
            if base<=address and address+size<=base+length:
                value=self.data[offset+address-base:offset+address-base+size]
                if len(value)!=size:break
                return value
        raise ValueError(f'unmapped/truncated ELF address 0x{address:x}')

    def word(self,address):return struct.unpack('>I',self.read(address))[0]

    def toc_float(self,pc,toc):
        word=self.word(pc)
        if word>>26 not in (32,48) or (word>>16)&31!=2:
            raise ValueError(f'expected TOC float load at 0x{pc:x}; different build')
        offset=struct.unpack('>h',struct.pack('>H',word&65535))[0]
        return struct.unpack('>f',self.read(toc+offset))[0]


def inspect(data):
    memory=ElfMemory(data)
    toc=memory.word(memory.entry+4)
    evidence={}
    for label,pc in {'flow_rate':0x4ead0,'flow_angle_degrees':0x4eaf8,
                     'second_flow_rate':0x4eb0c,'second_flow_angle_degrees':0x4eb14,
                     'transition_feather':0x9437c,'transition_slope':0x94390,
                     'tar_phong_exponent_branch0':0x94580,'tar_edge_specular_branch0':0x94584}.items():
        evidence[label]=dict(value=memory.toc_float(pc,toc),ppu_address=f'0x{pc:x}')
    # KbTarModel program selection. Protect the preview mapping against
    # silently treating a different executable as the examined disc build.
    dispatch = {
        0x96964: 0x817C013C,  # lwz r11,316(r28), material feature key
        0x968BC: 0x55600294,  # mask 0x00200000
        0x968C8: 0x801D0268,  # object flag at +616
        0x968D0: 0x419E07C8,  # zero branches to 0x97098
        0x970A0: 0x3D205555,  # signed division by three
        0x970A4: 0x817C0180,  # lwz r11,384(r28), parameter word 15
        0x970AC: 0x61295556,
        0x970B4: 0x7D2B4896,
        0x970B8: 0x7CAA4850,
        0x970BC: 0x54A0083C,
        0x970C0: 0x7C002A14,
        0x970C4: 0x7CA05850,  # r5 = selector % 3 for nonnegative selectors
        0x970DC: 0x38A50001,  # weighted pass base
        0x97164: 0x38A50004,  # rigid pass base
        0x43B708: 0x8016013C,
        0x43B70C: 0x54000294,  # same feature gates waterwave_n2
    }
    for pc, expected in dispatch.items():
        if memory.word(pc) != expected:
            raise ValueError(f'unexpected tar dispatch at 0x{pc:x}; different build')
    bindings=[]
    for texture,sampler,pc,slot,handle in [
        ('waterwave_n2','textureSamplerTar',0x43b730,0xd34,0xb94),
        ('AmbientSphere3','textureSamplerAmbient',0x43b948,0xd40,0xb9c),
        ('noise','textureSamplerAmbient',0x43b840,0xd4c,0xb9c),
    ]:
        if memory.word(pc)>>26!=32 or memory.word(pc)&65535!=slot or memory.word(pc+4)&65535!=handle:
            raise ValueError(f'unexpected texture binding at 0x{pc:x}; different build')
        if ('KB/texture/'+texture).encode()+b'\0' not in data:
            raise ValueError('missing original texture identifier')
        bindings.append(dict(resource='KB/texture/'+texture,sampler=sampler,
                             ppu_address=f'0x{pc:x}',conditional=texture!='waterwave_n2'))
    return dict(elf_sha256=hashlib.sha256(data).hexdigest(),constants=evidence,bindings=bindings,
                dispatch=dict(checked_instructions=len(dispatch), selector_word=15,
                              non_progressive_pass_bases=[1, 4], progressive_passes=[0, 7]),
                limitations=['flow rates are constructor defaults; map/runtime overrides remain possible',
                             'transition feather/slope belong to the engine transition branch; not a proven PV curve',
                             'tar Phong settings have additional material-selector branches',
                             'sampler state and framebuffer/postprocess capture are not inferred'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args();report=inspect(args.elf.read_bytes());text=json.dumps(report,indent=2)+'\n'
    if args.output:args.output.write_text(text)
    print(text,end='')

if __name__=='__main__':main()

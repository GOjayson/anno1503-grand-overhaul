"""Extend the staged native endless-game selector to the six retail language packs."""

import json

from .world_options import replace
from .world_runtime_build import RuntimeBuildError
from .world_scene_baselines import SCENES


_DIRECTORY = "developer/source/engine_resume/route_coverage/"
ROUTE_UNIT = _DIRECTORY + "selection.c"
ROUTE_HEADER = _DIRECTORY + "stock_endless_paths.h"

# The supported Dutch scenes retain their exact SHA-256 pins. Other localized
# files have one or two SHA-1 blocks in the retail manifest. Bind every block
# and the exact size on the same file handle before accepting a selection.
_CHECK_SCENE = b"""static int hashFile(const wchar_t *path,const WSStockEndlessPath *entry) {
    HANDLE file=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(file==INVALID_HANDLE_VALUE)return 0;
    BCRYPT_ALG_HANDLE algorithm=NULL;BCRYPT_HASH_HANDLE hash=NULL;
    unsigned char bytes[32768],digest[32];
    LARGE_INTEGER size;
    DWORD got=0,remaining=entry->size,at=0;
    const DWORD length=entry->sha256?32:20;
    int okay=0;
    if(!GetFileSizeEx(file,&size)||size.QuadPart!=entry->size)goto done;
    if(BCryptOpenAlgorithmProvider(&algorithm,entry->sha256?BCRYPT_SHA256_ALGORITHM:BCRYPT_SHA1_ALGORITHM,NULL,0)<0)goto done;
    while(remaining){
        DWORD chunk=remaining;
        if(!entry->sha256&&chunk>3145728u)chunk=3145728u;
        if(at+length>sizeof entry->digest||BCryptCreateHash(algorithm,&hash,NULL,0,NULL,0,0)<0)goto done;
        remaining-=chunk;
        while(chunk){
            DWORD amount=chunk>sizeof bytes?sizeof bytes:chunk;
            if(!ReadFile(file,bytes,amount,&got,NULL)||got!=amount||BCryptHashData(hash,bytes,got,0)<0)goto done;
            chunk-=got;
        }
        if(BCryptFinishHash(hash,digest,length,0)<0||memcmp(digest,entry->digest+at,length)!=0)goto done;
        BCryptDestroyHash(hash);hash=NULL;
        at+=length;
    }
    okay=1;
    done:if(hash)BCryptDestroyHash(hash);if(algorithm)BCryptCloseAlgorithmProvider(algorithm,0);CloseHandle(file);return okay;
}

"""


def stage_endless_routes(files: dict[str, bytes]) -> None:
    """Keep the original path classifier and replace only its staged file verification."""
    header = [
        "typedef struct WSStockEndlessPath { const char *path; uint32_t size; "
        "int sha256; unsigned char digest[40]; } WSStockEndlessPath;",
        "static const WSStockEndlessPath wsStockEndlessPaths[] = {",
    ]
    for relative, locales in SCENES.items():
        for locale, (size, digest) in locales.items():
            path = json.dumps(f"Languages/{locale}/Scenes/{relative}".replace("/", "\\"))
            use_sha256 = len(digest) == 64
            blocks = (size + 3145727) // 3145728
            if not 1 <= blocks <= 2 or not use_sha256 and len(digest) != blocks * 40:
                raise RuntimeBuildError("Incomplete endless scene fingerprint: " + relative)
            values = ",".join(f"0x{value:02x}" for value in bytes.fromhex(digest))
            header.append(f"{{{path},{size},{int(use_sha256)},{{{values}}}}},")
    header.append("};")
    data = files[ROUTE_UNIT]
    start = data.find(b"static int hashFile(")
    end = data.find(b"static int classifyAtRoot(")
    if not 0 < start < end:
        raise RuntimeBuildError("The reviewed scene selector source changed.")
    data = replace(data, data[start:end], _CHECK_SCENE, "endless scene verification")
    files[ROUTE_UNIT] = replace(data, b"hashFile(path,selected->sha256)", b"hashFile(path,selected)",
                                "stock endless scene identity")
    files[ROUTE_HEADER] = ("\n".join(header) + "\n").encode("ascii")

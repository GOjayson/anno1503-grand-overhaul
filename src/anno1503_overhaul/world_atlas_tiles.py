"""Extend the staged single-player exploration chart with tile discovery."""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_atlas_tiles(files: dict[str, bytes]) -> None:
    key = PRIVATE + 'start_visibility_chart.h'
    data = files[key]
    data = replace(data, b'unsigned char*bits;WSChartCell*cells;',
                   b'unsigned char*bits;WSChartCell*cells;\n uint32_t tileBytes;unsigned char*tileBits;',
                   'single-player tile chart')
    data = replace(data, b'free(c->bits);free(c->cells);', b'free(c->bits);free(c->tileBits);free(c->cells);',
                   'release the tile chart with its owning snapshot')
    data = replace(data, b' if(!n.bits||!n.cells){',
                   b' n.tileBytes=n.count>>3;n.tileBits=(unsigned char*)calloc(n.tileBytes,1);\n'
                   b' if(!n.bits||!n.cells||!n.tileBits){', 'allocate tile memory for each chart')
    data = replace(data, b'return c&&c->bits&&c->cells&&c->width==w',
                   b'return c&&c->bits&&c->cells&&c->tileBits&&c->tileBytes==(w*h>>3)&&c->width==w',
                   'verify tile buffer ownership')
    data = replace(data, b'static inline int wsChartCellValid(',
                   b'#include "atlas_tiles.inc"\nstatic inline int wsChartCellValid(', 'fine chart helpers')

    # Keep the existing map bytes and remembered figure records intact.
    # Both the inner and outer checksums already cover the entire payload.
    data = replace(data, b' uint64_t bound=128u+c->bitBytes+',
                   b' uint32_t tiles=0;if(!wsAtlasTileFormat(c,0,&tiles))'
                   b'return wsChError(error,cap,"Inconsistent discovered tile map.");\n'
                   b' uint64_t bound=128u+tiles+c->bitBytes+', 'bound the optional tile map')
    data = replace(data, b' uint32_t index=0,runs=0;',
                   b' if(tiles){memcpy(blob+108,"TIL1",4);wsChPut32(blob+112,tiles);'
                   b'memcpy(blob+cursor,c->tileBits,tiles);cursor+=tiles;}\n'
                   b' uint32_t index=0,runs=0;', 'write fine bits before figure runs')
    data = replace(data, b'mk=wsCh32(p+104);', b'mk=wsCh32(p+104),tiles=wsCh32(p+112);',
                   'read tile extension length')
    data = replace(data, b'(uint64_t)bits+mc+mk>payload', b'(uint64_t)bits+mc+mk+tiles>payload',
                   'exclude truncated fine charts')
    data = replace(data, b'!wsChZero(p+108,20)', b'!wsAtlasTileHeader(p,policy,count,tiles)',
                   'validate legacy or exact tile extension')
    data = replace(data, b'cursor=128u+bits+mk+mc;', b'cursor=128u+bits+mk+mc+tiles;',
                   'skip tile bytes in both decoding passes', 2)
    data = replace(data, b' cursor=128u+bits+mk+mc+tiles;index=0;',
                   b' if(tiles)memcpy(next.tileBits,p+128u+bits+mk+mc,tiles);\n'
                   b' uint32_t canonical=0;if(!wsAtlasTileFormat(&next,!tiles,&canonical)||canonical!=tiles){'
                   b'wsChartCoreFree(&next);return wsChError(error,cap,"Inconsistent discovered tile map.");}\n'
                   b' cursor=128u+bits+mk+mc+tiles;index=0;', 'validate or expand the staged tile map')
    files[PRIVATE + 'atlas_tiles.inc'] = atlas_source('atlas_tiles.inc')
    files[key] = data

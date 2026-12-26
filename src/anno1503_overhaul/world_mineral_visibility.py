"""Keep Terra Incognita's explored terrain separate from ore discovery.

Stage these changes for the current standalone single-player builder and
the Navy variants. Keep the import and historical runtimes reproducible.
"""
from .world_options import PRIVATE, replace


def terra_runtime(data: bytes) -> bytes:
    # HE's all-cities display mode can bypass its native discovery test.
    # Test the viewer's live bit at actor submission and again at sprite
    # submission, including the cached-context fast path. Never mark ore here.
    slow = b' if(a->vtable==0xf58e8u){float x,z;if(!wsVisibilityFloat(actor,a->xOffset'
    data = replace(data, slow, b''' if(a->vtable==0xf58e8u&&context->view.map==0){
  uint32_t known=0;
  if(context->view.viewer>=32||!wsCertRead((unsigned char*)actor+0x3c,&known,4)||
     !(known&(1u<<context->view.viewer)))return 0;
 }
''' + slow, 'Terra mineral discovery')
    fast = b'  if(a->vtable==0xf58e8u&&!wsVisibilityOreParentInContext(c,parent,x,z))return 1;'
    return replace(data, fast, fast + b'''
  if(a->vtable==0xf58e8u&&c->view.map==0&&
     (c->view.viewer>=32||!(wsU32((unsigned char*)actor+0x3c)&(1u<<c->view.viewer))))return 1;''',
                   'Terra cached mineral discovery')


def terra_fresh(data: bytes) -> bytes:
    # Generated islands can inherit player zero's bit from the template.
    # This function only runs on a certified pending new world, never a load.
    # Use the other end of the validated slot array to defer all flag writes
    # until ordinary mineral persistence and its postconditions have passed.
    loop = b' for(uint32_t i=0;i<planCount;i++){\n  const WSPlanIsland*p=&planned[i];'
    data = replace(data, loop, b''' size_t hidden=capacity;
 int32_t map=-1;
 int terra=wsVisibilityDecode(wsFreshVisibilityCode,&map,NULL)==1&&map==0;
''' + loop, 'Terra fresh mineral policy')
    shallow = b'    if(ident==1661&&left&&!disabled)shallow=(void*)def;'
    data = replace(data, shallow, shallow + b'''
    if(terra&&left){
     unsigned char*o=(unsigned char*)occ;
     uint32_t mask=0;
     if(wsCertPointer(o,0)!=w+0xf58e8u||wsCertPointer(o,0x10)!=island||
        !wsCertRead(o+0x3c,&mask,4))
      WS_MINERAL_PERSIST_FAIL("Cannot verify a fresh Terra Incognita mineral.");
     if(mask&1u){
      if(count>=hidden||!wsMineralPersistenceWritable(o+0x3c,4))
       WS_MINERAL_PERSIST_FAIL("Cannot initialize Terra Incognita mineral discovery.");
      candidates[--hidden].occurrence=o;
     }
    }''', 'Terra fresh mineral validation')
    data = replace(data, b'if(count>=capacity||!wsCertMethod', b'if(count>=hidden||!wsCertMethod',
                   'Terra mineral candidate capacity')
    done = b' free(candidates);return 1;'
    return replace(data, done, b''' for(size_t i=hidden;i<capacity;i++){
  unsigned char*o=(unsigned char*)candidates[i].occurrence;
  __atomic_fetch_and((uint32_t*)(o+0x3c),~1u,__ATOMIC_RELAXED);
 }
''' + done, 'Terra fresh mineral initialization')


def stage_terra_minerals(files: dict[str, bytes]) -> None:
    runtime = PRIVATE + 'start_visibility_runtime.inc'
    fresh = PRIVATE + 'mineral_persistence.inc'
    files[runtime] = terra_runtime(files[runtime])
    files[fresh] = terra_fresh(files[fresh])

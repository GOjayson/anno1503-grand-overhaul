/* Only read the installed History Edition's own artwork. The SHA covers
 * the exact buffer from which the palette and bounded scanlines are read.
 * The HUD owns the result and calls this once, outside its drawing loop. */
#ifdef _WIN32
#include <bcrypt.h>
static int wsSoilFile(const WCHAR*leaf,unsigned char*bytes,DWORD length,const char*expected){
 WCHAR path[1024];
 DWORD n=GetModuleFileNameW(NULL,path,1024),got=0;
 if(!n||n>=1024)return 0;
 while(n&&path[n-1]!=L'\\')n--;
 size_t tail=wcslen(leaf)+1;
 if(!n||n+tail>1024)return 0;
 memcpy(path+n,leaf,tail*sizeof(WCHAR));
 HANDLE f=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,
                      FILE_FLAG_OPEN_REPARSE_POINT,NULL);
 if(f==INVALID_HANDLE_VALUE)return 0;
 BY_HANDLE_FILE_INFORMATION info;
 int ok=GetFileType(f)==FILE_TYPE_DISK&&GetFileInformationByHandle(f,&info)&&
        !(info.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY))&&
        !info.nFileSizeHigh&&info.nFileSizeLow==length&&
        ReadFile(f,bytes,length,&got,NULL)&&got==length;
 CloseHandle(f);
 if(!ok)return 0;
 BCRYPT_ALG_HANDLE alg=NULL;BCRYPT_HASH_HANDLE hash=NULL;
 unsigned char digest[32];
 ok=BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,NULL,0)>=0&&
    BCryptCreateHash(alg,&hash,NULL,0,NULL,0,0)>=0&&BCryptHashData(hash,bytes,length,0)>=0&&
    BCryptFinishHash(hash,digest,sizeof digest,0)>=0;
 if(hash)BCryptDestroyHash(hash);
 if(alg)BCryptCloseAlgorithmProvider(alg,0);
 if(!ok)return 0;
 static const char hex[]="0123456789abcdef";
 for(unsigned i=0;i<32;i++)
  if(expected[2*i]!=hex[digest[i]>>4]||expected[2*i+1]!=hex[digest[i]&15])return 0;
 return 1;
}

/* Bounds refer to the two fingerprinted .tex files, including their HEADs.
 * Expand the indexed runs into a private square, then sample the centres
 * of 30x30 cells. Extend the previous colour over tiny transparent gaps. */
static int wsSoilTile(const unsigned char*data,unsigned size,unsigned palette,unsigned start,
                      unsigned end,unsigned side,uint32_t*out){
 if(palette>size||size-palette<1024||start>=end||end>size||(side!=30&&side!=50))return 0;
 unsigned char image[50*50];
 for(unsigned y=0;y<side;y++){
  unsigned x=0;
  for(;;){
   if(start>=end)return 0;
   unsigned skip=data[start++];
   if(skip>=254){
    if(x!=side||skip!=(y==side-1?255u:254u))return 0;
    break;
   }
   if(start>=end||skip>side-x||(skip&&!x))return 0;
   unsigned count=data[start++];
   if(!count||count>end-start||count>side-x-skip)return 0;
   if(skip)memset(image+y*side+x,image[y*side+x-1],skip);
   x+=skip;
   memcpy(image+y*side+x,data+start,count);x+=count;start+=count;
  }
 }
 if(start!=end)return 0;
 for(unsigned y=0;y<30;y++)for(unsigned x=0;x<30;x++){
  unsigned index=image[((2*y+1)*side/60)*side+(2*x+1)*side/60];
  const unsigned char*p=data+palette+4*index;
  out[y*30+x]=((uint32_t)p[2]<<16)|((uint32_t)p[1]<<8)|p[0];
 }
 return 1;
}

static int wsSoilArt(uint32_t pixels[3][30*30]){
 unsigned char*data=(unsigned char*)HeapAlloc(GetProcessHeap(),0,310259);
 if(!data)return 0;
 /* STATUSBAR_ROSHTOFFE + 0 and + 3, then the native potato field frame. */
 uint32_t result[3][900];
 int ok=wsSoilFile(L"ToolGfx\\statusbaraddon.tex",data,310259,
         "9854309a6ee89681dc96a8622fe6d01c92fd478b98f426879cfef754f8884191")&&
        wsSoilTile(data,310259,4312,92645,93635,30,result[0])&&
        wsSoilTile(data,310259,4312,95891,96881,30,result[2])&&
        wsSoilFile(L"ToolGfx\\Kartoffelfeld.tex",data,3825,
         "69d40d37d869fc4e1e098c4474ebc8ccaae91fa24327fef1b98749e592503e25")&&
        wsSoilTile(data,3825,56,1172,3825,50,result[1]);
 HeapFree(GetProcessHeap(),0,data);
 if(ok)memcpy(pixels,result,sizeof result);
 return ok;
}
#endif

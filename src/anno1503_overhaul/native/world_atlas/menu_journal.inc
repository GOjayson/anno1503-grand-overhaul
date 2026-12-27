/* Share the preset's public values only. Neither paths nor a native memory
 * image travel with a map. The receiver builds and validates its own plan.
 * The exact generator is part of the code, even when two builds happen to
 * accept the same preset fields. The CRC detects transcription mistakes. */
static const char wsCodeHeader[] = "A1503-1." WS_WORLD_OPTIONS_GENERATOR ".";
static const char wsCodeDigits[] =
 "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
enum {
 WS_CODE_FIELDS = sizeof wsPresetFields / sizeof wsPresetFields[0],
 WS_CODE_CAP = sizeof wsCodeHeader + 7 * WS_CODE_FIELDS + 9
};
_Static_assert((1 + WS_CODE_FIELDS) * sizeof(uint32_t) == sizeof(WSSettings),
               "Update the world code and preset fields together");

static uint32_t wsCodeChecksum(const char *text, size_t count){
 uint32_t crc = UINT32_MAX;
 for(size_t i=0; i<count; ++i){
  crc ^= (unsigned char)text[i];
  for(int bit=0; bit<8; ++bit)crc = (crc>>1) ^ ((crc&1u)?0xedb88320u:0u);
 }
 return ~crc;
}

/* Five payload bits per character, low groups first. Zigzag keeps -1 (the
 * automatic start sentinel) as small as the common nonnegative options. */
static int wsCodeEncode(const WSSettings *s, char out[WS_CODE_CAP]){
 if(s->size!=sizeof *s)return 0;
 size_t at=sizeof wsCodeHeader-1;
 memcpy(out,wsCodeHeader,at);
 for(size_t i=0; i<WS_CODE_FIELDS; ++i){
  const WSMenuPresetField *field=&wsPresetFields[i];
  uint32_t v;
  memcpy(&v,(const unsigned char*)s+field->offset,sizeof v);
  if(!field->unsignedValue)v=(v<<1) ^ (0u-(v>>31));
  do{
   out[at++]=wsCodeDigits[(v&31u)|(v>=32u?32u:0u)];
   v>>=5;
  }while(v);
 }
 return snprintf(out+at,WS_CODE_CAP-at,".%08X",wsCodeChecksum(out,at))==9;
}

static int wsCodeDecode(const char *text,size_t length,WSSettings *out){
 size_t at=sizeof wsCodeHeader-1;
 if(length<at+WS_CODE_FIELDS+9u || length>=WS_CODE_CAP || memcmp(text,wsCodeHeader,at))return 0;
 size_t end=length-9u;
 char trailer[10];
 if(snprintf(trailer,sizeof trailer,".%08X",wsCodeChecksum(text,end))!=9 ||
    memcmp(trailer,text+end,9))return 0;
 WSSettings s={0};
 s.size=sizeof s;
 for(size_t i=0; i<WS_CODE_FIELDS; ++i){
  const WSMenuPresetField *field=&wsPresetFields[i];
  uint32_t v=0;
  for(unsigned shift=0;;shift+=5){
   if(at>=end || !text[at])return 0;
   const char *digit=strchr(wsCodeDigits,text[at++]);
   if(!digit)return 0;
   unsigned value=(unsigned)(digit-wsCodeDigits);
   if((shift==30 && value>3u) || (shift && !value))return 0;
   v|=(value&31u)<<shift;
   if(!(value&32u))break;
  }
  if(!field->unsignedValue)v=(v>>1)^(0u-(v&1u));
  memcpy((unsigned char*)&s+field->offset,&v,sizeof v);
 }
 if(at!=end)return 0;
 *out=s;
 return 1;
}

static int wsCodeCopy(HWND window,const WSSettings *s){
 char text[WS_CODE_CAP];
 if(!wsCodeEncode(s,text))return 0;
 size_t count=strlen(text)+1;
 HGLOBAL data=GlobalAlloc(GMEM_MOVEABLE,count*sizeof(wchar_t));
 if(!data)return 0;
 wchar_t *wide=(wchar_t*)GlobalLock(data);
 if(!wide){GlobalFree(data);return 0;}
 for(size_t i=0;i<count;++i)wide[i]=(wchar_t)text[i];
 GlobalUnlock(data);
 int sent=0;
 if(OpenClipboard(window)){
  sent=EmptyClipboard() && SetClipboardData(CF_UNICODETEXT,data)!=NULL;
  CloseClipboard();
 }
 if(!sent)GlobalFree(data);
 return sent;
}

static int wsCodeWhitespace(char c){
 return c==' ' || c=='\r' || c=='\n' || c=='\t';
}

static int wsCodePaste(HWND window,WSSettings *result){
 if(!OpenClipboard(window))return 0;
 HGLOBAL data=GetClipboardData(CF_UNICODETEXT);
 const wchar_t *wide=data?(const wchar_t*)GlobalLock(data):NULL;
 char text[WS_CODE_CAP+32];
 size_t count=0;
 int terminated=0;
 if(wide){
  size_t available=GlobalSize(data)/sizeof(wchar_t);
  while(count<available && count<sizeof text){
   if(!wide[count]){terminated=1;break;}
   if((unsigned)wide[count]>127u)break;
   text[count]=(char)wide[count];
   ++count;
  }
  GlobalUnlock(data);
 }
 CloseClipboard();
 if(!terminated)return 0;
 size_t first=0;
 while(first<count && wsCodeWhitespace(text[first]))++first;
 while(count>first && wsCodeWhitespace(text[count-1]))--count;
 return wsCodeDecode(text+first,count-first,result);
}

/* Editing controls changes the current roll in place. Changing the seed,
 * regenerating, or explicitly importing a code starts a new entry. Back and
 * forward restore a checked plan, never an old set of unverified pixels. */
static void wsJournalButtons(DialogState *d){
 EnableWindow(GetDlgItem(d->window,ID_HISTORY_PREV),
              d->journalAt>0 || (!d->previewValid && d->journalCount>0));
 EnableWindow(GetDlgItem(d->window,ID_HISTORY_NEXT),d->journalAt+1<d->journalCount);
 EnableWindow(GetDlgItem(d->window,ID_COPY_WORLD),d->previewValid);
}

static void wsJournalRecord(DialogState *d,int regenerate){
 if(d->journalReplay || !d->previewValid)return;
 const WSSettings *s=&d->previewSettings;
 int count=d->journalCount;
 if(count && !memcmp(s,&d->journal[d->journalAt],sizeof *s)){
  wsJournalButtons(d);
  return;
 }
 if(count){
  count=d->journalAt+1;
  if(!regenerate && s->mapSeed==d->journal[d->journalAt].mapSeed)--count;
 }
 if(count==(int)(sizeof d->journal / sizeof d->journal[0])){
  --count;
  memmove(d->journal,d->journal+1,(size_t)count*sizeof *s);
 }
 d->journal[count]=*s;
 d->journalAt=count;
 d->journalCount=count+1;
 wsJournalButtons(d);
}

static int wsJournalAllowReveal(DialogState *d,const WSSettings *s){
 if(!s->mapVisibility || !wsMenuMapConcealed(d))return 1;
 return MessageBoxA(d->window,
  "This setup shows the map. Leave Terra Incognita and reveal its islands?",
  "Reveal map",MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2)==IDYES;
}

static int wsJournalGenerate(DialogState *d,const WSSettings *s){
 /* Discard stale preview geometry before a visibility change can repaint it. */
 invalidatePreview(d);
 wsMenuApplySettings(d,s);
 if(!generatePreview(d,0))return 0;
 if(!memcmp(&d->previewSettings,s,sizeof *s))return 1;
 invalidatePreview(d);
 return 0;
}

static void wsJournalCommand(DialogState *d,int id){
 if(d->creating || d->previewBusy || d->done || d->journalReplay)return;
 if(id==ID_COPY_WORLD){
  if(!d->previewValid || !collect(d) || memcmp(&d->settings,&d->previewSettings,sizeof d->settings)){
   status(d,"Wait for a valid map before copying its world code.");
   return;
  }
  status(d,wsCodeCopy(d->window,&d->previewSettings)?
         "World code copied. It includes the seed and all world settings.":
         "Could not copy the world code. Check the clipboard and try again.");
  return;
 }
 WSSettings target;
 int index=d->journalAt;
 if(id==ID_PASTE_WORLD){
  if(!wsCodePaste(d->window,&target)){
   status(d,"Copy the complete world code from a matching World Settings version and try again.");
   return;
  }
 }else{
  if(id==ID_HISTORY_NEXT)++index;
  else if(id==ID_HISTORY_PREV){if(d->previewValid)--index;}
  else return;
  if(index<0 || index>=d->journalCount)return;
  target=d->journal[index];
 }
 char error[512]={0};
 if(!WorldSettingsValidateSettings(&target,error,sizeof error)){status(d,error);return;}
 if(!wsJournalAllowReveal(d,&target))return;
 KillTimer(d->window,WS_PREVIEW_TIMER);
 int previousValid=d->previewValid;
 WSSettings previous=d->previewSettings;
 d->journalReplay=1;
 int ok=wsJournalGenerate(d,&target);
 if(!ok && previousValid){
  if(wsJournalGenerate(d,&previous))
   status(d,"This world could not be generated. Your previous map was restored.");
 }
 d->journalReplay=0;
 if(ok){
  if(id==ID_PASTE_WORLD)wsJournalRecord(d,1);
  else d->journalAt=index;
  char text[160];
  snprintf(text,sizeof text,"%s  Map %d of %d.%s",
           id==ID_PASTE_WORLD?"World code loaded.":"Map restored.",
           d->journalAt+1,d->journalCount,
           wsMenuMapConcealed(d)?" Terra Incognita keeps the preview hidden.":"");
  status(d,text);
 }
 wsJournalButtons(d);
}

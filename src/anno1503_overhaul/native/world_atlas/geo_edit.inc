/* The planner and the game see the same settings. Permanent pins survive a
 * reroll. Temporary pins preserve every other island during an individual edit. */
static void wsJournalRecord(DialogState*,int);
static void wsGeoRelease(DialogState*d,int all){
 for(int i=0;i<128;i++)if(all||d->geoPins[i].flags==11u)d->geoPins[i]=(WSGeoPin){0};
}
static int wsGeoLocked(const WSGeoPin*p){return (p->flags&1u)&&!(p->flags&8u);}
static int wsGeoVisible(DialogState*d){
 return d->previewValid&&d->previewCount<=128&&!wsMenuMapConcealed(d);
}
static void wsGeoRefresh(DialogState*d){
 HWND w=d->window;
 int visible=wsGeoVisible(d),i=d->inspectedIsland;
 int selected=visible&&i>=0&&(uint32_t)i<d->previewCount,locks=0;
 int counts[6][3]={{0}};
 for(int j=0;j<128;j++)locks+=wsGeoLocked(&d->geoPins[j]);
 if(visible)for(uint32_t j=0;j<d->previewCount;j++){
  const WSPlanIsland*p=&d->previewIslands[j];
  WSIslandDetails info={0};info.size=sizeof info;
  if(p->climate>=6||p->cultures||!WorldSettingsIslandDetails(j,&info)||info.faction)continue;
  unsigned size=p->width>p->height?p->width:p->height;
  counts[p->climate][size<128?0:size==128?1:2]++;
 }
 for(int j=0;j<6;j++){
  char numbers[32]="-";
  if(visible)snprintf(numbers,sizeof numbers,"%d / %d / %d",counts[j][0],counts[j][1],counts[j][2]);
  SetDlgItemTextA(w,ID_GEO_COUNTS+j,numbers);
 }
 int locked=selected&&wsGeoLocked(&d->geoPins[i]);
 int turn=selected&&wsGeoRotationEligible(d->previewIslands[i].templateIndex);
 int swap=selected&&wsGeoReplacementAvailable(d->previewIslands[i].templateIndex,&d->previewSettings);
 SetDlgItemTextA(w,ID_GEO_LOCK,locked?"Unlock island":"Lock island");
 EnableWindow(GetDlgItem(w,ID_GEO_LOCK),selected);
 EnableWindow(GetDlgItem(w,ID_GEO_ROTATE),turn);
 EnableWindow(GetDlgItem(w,ID_GEO_REPLACE),swap);
 EnableWindow(GetDlgItem(w,ID_GEO_UNLOCK),locks&&!wsMenuMapConcealed(d));
 EnableWindow(GetDlgItem(w,ID_GEO_MOVE),visible);
 char note[150]="Choose land on the chart.";
 if(wsMenuMapConcealed(d))strcpy(note,"Island editing is hidden in Terra incognita.");
 else if(selected)snprintf(note,sizeof note,"Island %d at %u, %u. %d locked. %s",i+1,d->previewIslands[i].x,
  d->previewIslands[i].y,locks,!turn?"This shape cannot rotate.":!swap?"No matching replacement.":"Edits lock this island.");
 else if(locks)snprintf(note,sizeof note,"%d locked. Unlock all if the map no longer fits.",locks);
 SetDlgItemTextA(w,ID_GEO_NOTE,note);
}
static void wsGeoEdit(DialogState*d,int action,int dx,int dy){
 int i=d->inspectedIsland;
 if(d->previewBusy||d->creating||d->done||wsMenuMapConcealed(d))return;
 if(action==ID_GEO_UNLOCK&&!d->previewValid){
  wsGeoRelease(d,1);generatePreview(d,0);return;
 }
 if(!wsGeoVisible(d))return;
 if(action!=ID_GEO_UNLOCK&&(i<0||(uint32_t)i>=d->previewCount))return;
 WSGeoPin previous[128];
 memcpy(previous,d->geoPins,sizeof previous);
 for(uint32_t j=0;j<d->previewCount;j++){
  const WSPlanIsland*p=&d->previewIslands[j];
  uint32_t flags=action!=ID_GEO_UNLOCK&&wsGeoLocked(previous+j)?3u:11u;
  d->geoPins[j]=(WSGeoPin){flags,p->templateIndex,p->x,p->y,p->rotation};
 }
 if(action!=ID_GEO_UNLOCK){
  WSGeoPin*p=d->geoPins+i;
  p->flags=3u;
  if(action==ID_GEO_LOCK&&wsGeoLocked(previous+i))p->flags=11u;
  if(action==ID_GEO_ROTATE)p->rotation=(p->rotation+1u)%4u;
  if(action==ID_GEO_REPLACE)p->flags=6u;
  if(action==ID_GEO_MOVE){p->x+=dx;p->y+=dy;}
 }
 KillTimer(d->window,WS_PREVIEW_TIMER);
 d->journalReplay=1;
 int ok=generatePreview(d,0);
 if(ok&&action==ID_GEO_REPLACE){
  /* Store the actual choice so that later edits never re-run a replacement. */
  const WSPlanIsland*p=&d->previewIslands[i];
  d->geoPins[i]=(WSGeoPin){3u,p->templateIndex,p->x,p->y,p->rotation};
  ok=generatePreview(d,0);
 }
 if(!ok){
  char error[512]={0};GetDlgItemTextA(d->window,ID_STATUS,error,sizeof error);
  memcpy(d->geoPins,previous,sizeof previous);
  if(generatePreview(d,0))status(d,error[0]?error:"Edit rejected. The previous map was restored.");
 }
 d->journalReplay=0;
 if(ok){
  wsJournalRecord(d,1);
  status(d,"Map updated. Previous undoes this edit. Regenerate keeps locked islands in place.");
 }
}
static int wsGeoCommand(DialogState*d,int id,int notice){
 if(d->creating||notice!=BN_CLICKED)return 0;
 if(id==ID_GEO_NAV||id==ID_GEO_TERRAIN){wsMenuPage(d,id==ID_GEO_NAV?9:10);return 1;}
 if(id>=ID_GEO_LOCK&&id<=ID_GEO_UNLOCK){wsGeoEdit(d,id,0,0);return 1;}
 if(id==ID_GEO_MOVE){
  status(d,SendDlgItemMessageA(d->window,id,BM_GETCHECK,0,0)==BST_CHECKED?
    "Drag land to move it in 8-tile steps. Drag the sea to pan.":"Drag to pan. Click land to inspect it.");
  return 1;
 }
 if(id==ID_GEO_CLEAR){
  d->creating=1;
  for(int j=0;j<24;j++)SetDlgItemTextA(d->window,ID_GEO_EMPTY+j,"Any");
  d->creating=0;wsGeoRelease(d,0);generatePreview(d,0);return 1;
 }
 return 0;
}

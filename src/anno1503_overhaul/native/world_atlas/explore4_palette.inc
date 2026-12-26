static uint32_t wsExploreCover(void){
 const WSLiving*o=WorldSettingsLiving();
 return !o?0xff000000u:o->fogPalette==1?0xff10263eu:o->fogPalette==2?0xffcbb183u:0xff000000u;
}
static void wsExploreDrawPins(const WSVisibilityExplorationSurface*s){
 if(!wsExplorePins.count||s->view.enemy||s->view.map>1)return;
 int width=s->viewport[2]-s->viewport[0],height=s->viewport[3]-s->viewport[1];
 for(unsigned i=0;i<wsExplorePins.count;i++){
  unsigned x=wsExplorePins.x[i],z=wsExplorePins.z[i];
  if(wsAtlasTileFog(&s->view,x,z)!=WS_ATLAS_REMEMBERED)continue;
  double u=s->matrix[0]*(x+.5)+s->matrix[2]*(z+.5)+s->matrix[4]+s->matrix[6]-s->viewport[0];
  double v=s->matrix[7]-s->viewport[1]-s->matrix[5]-s->matrix[1]*(x+.5)-s->matrix[3]*(z+.5);
  if(!(u>=4&&u<width-4&&v>=4&&v<height-4))continue;
  for(int j=-3;j<=3;j++)for(int k=-3;k<=3;k++){
   int r=abs(j)+abs(k);
   if(r<2||r>3)continue;
   uint32_t ink=r==2?0x00ffd682u:0x00422612u;
   memcpy(s->pixels+4*((size_t)((int)v+j)*s->rowPixels+(int)u+k),&ink,3);
  }
 }
}

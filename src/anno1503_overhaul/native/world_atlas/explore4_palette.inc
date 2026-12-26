static uint32_t wsExploreCover(void){
 const WSLiving*o=WorldSettingsLiving();
 return !o?0xff000000u:o->fogPalette==1?0xff10263eu:o->fogPalette==2?0xffcbb183u:0xff000000u;
}

#pragma once
#include <cstdio>
#include <cstdlib>
#include <string>
#include <cstring>
#include "esphome/core/log.h"
struct Sim { int low=0, high=0, joined=0; float volt=0; std::string cmd="-"; };
inline void sim_read();
inline Sim &sim() { static Sim s; return s; }
// Like the real ADC: the very first sample is already a real one, not a default 0 V
inline float sim_volt() { sim_read(); return sim().volt; }
inline void sim_read() { FILE *f=fopen(getenv("SIM_IN"),"r"); if(!f) return; char c[32]; int l,h,j; float v;
  if (fscanf(f,"%d %d %f %d %31s",&l,&h,&v,&j,c)==5) { sim().low=l; sim().high=h; sim().volt=v; sim().joined=j; sim().cmd=c; } fclose(f); }
inline bool sim_joined() { return sim().joined; }
inline void sim_out(const char *n, bool st) { if (strcmp(n,"onboard_user_led")==0) return; static std::string last; std::string now=std::string(n)+(st?"1":"0"); if(now==last) return; last=now; ESP_LOGI("SIM","%s=%s",n,st?"on":"off"); }

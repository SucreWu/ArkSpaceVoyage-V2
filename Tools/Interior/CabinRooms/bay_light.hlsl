// 山脊、车轨和舷窗的位置保持不变。将另一张既有星图的上半部用作夜间悬海的星点。
float3 day = saturate(ViewColor.rgb);
float windows = smoothstep(.035,.28,day.r-day.b)*smoothstep(.40,.84,day.r);
float upper = 1.-smoothstep(.31,.59,Coords.y);
float3 sky = StarLayer.rgb;
float3 night = day*float3(.048,.102,.25)+float3(.001,.003,.013);
night += windows*float3(.57,.247,.06);
night += upper*saturate(sky*float3(1.4,1.73,1.94));
return lerp(night,day,saturate(Cycle));

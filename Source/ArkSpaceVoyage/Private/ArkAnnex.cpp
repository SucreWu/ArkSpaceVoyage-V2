#include "ArkInterior.h"
#include "ArkHydroCell.h"

namespace
{
    constexpr uint32 Hull = 0xd2d9d5;
    constexpr uint32 Frame = 0x303d49;
    constexpr uint32 Coal = 0x11202c;
    constexpr uint32 Brass = 0xd49a59;
    const uint32 Jade = FArkRoom::Glow(0x74ffc3, 1.6f);
    const uint32 Amber = FArkRoom::Glow(0xffad54, 1.7f);
    const uint32 White = FArkRoom::Glow(0xfff0ce, 2.4f);

    // 叶片沿主脉折叠，错开各层冠幅，保持低面数与清晰的剪影。
    void Seedling(FArkRoom& R, FVector Root, FRandomStream& Random)
    {
        const double Start = Random.FRand()*6.28;
        for (int32 I=0; I<7; ++I)
        {
            const double A = Start+2.4*I;
            const double Size = 0.18+Random.FRand()*0.15;
            const FVector Along(FMath::Cos(A)*Size, FMath::Sin(A)*Size, 0);
            const FVector Side(-Along.Y*0.32, Along.X*0.32, 0);
            const FVector Mid = Root+Along*0.54+FVector(0,0,0.11+0.019*I);
            const FVector Spine = Mid+FVector(0,0,0.04);
            const FVector Tip = Root+Along+FVector(0,0,0.09+0.035*I);
            R.Quad(Root, Mid+Side, Tip, Spine, I%2 ? 0x409873 : 0x7cae55);
            R.Quad(Root, Spine, Tip, Mid-Side, I%3 ? 0xa9dc66 : 0x55c098);
        }
    }

    void GrowRack(FArkRoom& R, int32 Bay, double Side, FRandomStream& Random, bool bRefit)
    {
        const double X = ArkHydro::CenterX + 3.25*Bay;
        const double Y = Side*ArkHydro::CenterY;
        const bool bPilot = bRefit && Bay == 0 && Side > 0;
        const bool bAtWindow = bRefit && Bay == 2;
        // 原立柱和托板外缘都在 0.535 米。立柱外移 8 毫米，避免移动端斜视时交替闪片，保留原碰撞宽度。
        const double Upright = bRefit ? 0.498 : 0.49;
        R.Block(X-1.38,Y-0.56,X+1.38,Y+0.56);
        for (double S : {-1.,1.})
        {
            for (double T : {-1.,1.})
            {
                R.Box({X+1.28*S,Y+T*Upright,1.56},{0.09,0.09,3.12},Frame);
                R.Box({X+1.28*S,Y+T*0.54,2.77},{0.044,0.025,0.35},Jade);
            }
            R.Cylinder({X+1.15*S,Y,0.27},0.19,0.54,Frame,12);
        }
        for (int32 I=0; I<3; ++I)
        {
            const double Z = ArkHydro::Height(I);
            // 旧格单独留在工作线程的几何数据中，沿用同一随机序列。成功装配后不向 GPU 发送该格。
            const bool bReserve = bPilot && I == ArkHydro::Level;
            if (bReserve)
            {
                R.HydroReserve = R.Parts.AddDefaulted();
                R.Current = R.HydroReserve;
            }
            R.Box({X,Y,Z},{2.72,1.07,0.18},Hull);
            R.Box({X,Y,Z+0.09},{2.47,0.92,0.035},0x154548);
            R.Box({X,Y,Z+0.73},{2.65,0.75,0.064},Frame);
            for (double S : {-1.,1.})
            {
                R.Box({X,Y+S*0.28,Z+0.69},{2.37,0.112,0.028},bAtWindow ? R.Glow(0xc3d6d4,0.83f) : White);
                R.Box({X,Y+S*0.541,Z},{2.54,0.025,0.052},0x456576);
                R.Box({X+0.81,Y+S*0.558,Z},{0.49,0.015,0.03},bAtWindow ? R.Glow(0x74cbbc,0.70f) : Jade);
                for (int32 K=0; K<5; ++K)
                {
                    const FVector Base(X-0.96+K*0.48,Y+S*0.22,Z+0.135);
                    R.Cylinder(Base,0.137,0.075,Coal,8);
                    Seedling(R,Base+FVector(0,0,0.035),Random);
                }
            }
            if (bReserve) R.Current = 0;
        }
    }

    void WatchTable(FArkRoom& R, double Y)
    {
        const FVector C(-3.9,Y,1.05);
        R.Block(-5.2,Y-1.3,-2.6,Y+1.3);
        R.Cylinder({C.X,Y,0.5},0.72,1.0,Frame,12);
        R.Cylinder(C,1.34,0.23,Coal,12);
        R.Arc(C,1.22,1.35,0.27,0,360,Brass,12);
        for (int32 I=1; I<=4; ++I)
        {
            R.Arc(C+FVector(0,0,0.123),0.28*I,0.28*I+0.012,0.01,0,360,I==4?Amber:Jade,48);
        }
        for (int32 I=0; I<9; ++I)
        {
            const double A = I*2.17;
            const FVector P = C+FVector(FMath::Cos(A)*0.107*I,FMath::Sin(A)*0.107*I,0.125);
            const FVector Q = P+FVector(0,0,0.18+0.04*(I%5));
            R.Beam(P,Q,0.012,0.012,0x5486a0);
            R.Box(Q,{0.076,0.076,0.076},I%4 ? Jade : Amber,FRotator(45,30,0));
        }
    }

    void Bulkhead(FArkRoom& R)
    {
        for (double S : {-1.,1.})
        {
            R.Box({0,S*3.37,2.2},{0.32,3.92,4.4},Frame);
            R.Box({0,S*1.44,1.64},{0.56,0.19,3.28},Hull);
            R.Box({0,S*1.32,1.64},{0.39,0.05,3.28},Jade);
            R.BeginMotion({0,S*0.676,1.6}, FRotator::ZeroRotator, {0,S*1.39,0});
            R.Box({0,S*0.676,1.6},{0.14,1.35,3.2},Hull);
            R.Box({0,S*0.66,1.84},{0.16,1.26,0.76},Coal);
            R.Box({0,S*0.66,1.84},{0.17,1.13,0.62},0x235357);
            R.Box({0,S*0.054,1.6},{0.21,0.10,3.2},Frame);
            R.Box({0,S*0.055,1.85},{0.23,0.034,1.37},Jade);
            R.EndMotion();
        }
        R.Box({0,0,3.8},{0.53,3.15,1.2},Frame);
        R.Box({0,0,3.3},{0.55,2.75,0.066},Jade);
    }
}

bool AnnexFloor(double X, double Y, float Opening)
{
    if (X < -7.46 || X > 11.48 || FMath::Abs(Y)>4.58) return false;
    if (FMath::Abs(X)<0.56 && (FMath::Abs(Y)>1.0 || Opening<0.93f)) return false;
    return true;
}

void BuildAnnex(FArkRoom& R, bool bPilot)
{
    FRandomStream Random(71208);
    R.Box({2,0,-0.14},{20,10,0.28},0x697982);
    R.Box({2,0,4.48},{20,10,0.16},Frame);
    R.Box({-8,0,2.2},{0.18,10,4.4},Coal);
    R.Box({-7.88,0,1.65},{0.12,3.24,3.3},0x61524d);
    for (double S : {-1.,1.})
    {
        R.Box({2,5*S,2.2},{20,0.19,4.4},0x455662);
        R.Box({-7.78,S*1.51,1.68},{0.11,0.08,3.36},Amber);
        R.Box({-4,S*1.12,0.012},{7.96,0.075,0.018},Amber);
        R.Box({6,S*1.12,0.012},{11.96,0.075,0.018},Jade);
        WatchTable(R, S*3.04);
        for (int32 I=0; I<3; ++I)
        {
            GrowRack(R, I, S, Random, bPilot);
        }
        for (int32 I=0; I<=10; ++I)
        {
            const double X = -7.90+I*1.98;
            R.Box({X,S*4.88,1.83},{0.17,0.18,3.66},Hull);
            R.Beam({X,S*4.88,3.54},{X,S*3.62,4.33},0.20,0.23,Hull);
            R.Box({X,S*1.84,4.29},{0.18,3.89,0.18},Hull);
            const uint32 GrowLight = bPilot && X>7.5 ? R.Glow(0xc3d6d4,0.92f) : White;
            R.Box({X,S*1.3,4.17},{0.09,1.81,0.064},X>0 ? GrowLight : Amber);
            R.Box({X,S*2.5,0.003},{0.022,5,0.006},Frame);
        }
    }
    Bulkhead(R);
    if (bPilot)
    {
        ArkHydro::BuildWindow(R, Random);
        return;
    }
    // 观察窗外的星点与行星各有真实纵深，近窗横移时仍有视差。
    R.Box({12,0,0.42},{0.45,10,0.84},Hull);
    R.Box({12,0,4},{0.45,10,0.8},Hull);
    R.Box({12,0,0.89},{0.49,10,0.08},Jade);
    for (int I=-2; I<=2; ++I) R.Box({12,I*2.4,2.17},{0.42,0.089,3.1},Frame);
    R.Box({28,0,2},{0.2,84,46},0x030920);
    for (int32 I=0; I<620; ++I)
    {
        const FVector P(26,Random.FRandRange(-22.f,22.f),Random.FRandRange(-11.f,14.f));
        R.Tri(P,P+FVector(0,0.035,0),P+FVector(0,0,0.04),White);
    }
    const FRotator View(90,0,0);
    R.Cylinder({22,1.1,-3.13},6.15,0.1,0x143864,64,View);
    for (int I=0; I<12; ++I)
    {
        R.Arc({22,1.1,-3.13},6.15+0.061*I,6.218+0.061*I,0.11,0,360,
              R.Glow(0x66bcff,0.15f+0.11f*I),64,View);
    }
}

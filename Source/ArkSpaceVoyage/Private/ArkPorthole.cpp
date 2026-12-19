#include "ArkHydroCell.h"
#include "ArkInterior.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

namespace
{
    constexpr double WindowX = 12.0;
    constexpr double Sight = 2.22;
    constexpr double HalfHeight = 1.30;
    constexpr double Middle = 1.88;
    constexpr double Radius = 6.15;
    const FVector Sea(22,1.10,-3.13);

    // 窗扇的八边压框、耐候胶圈和内侧倒角都进入同一舱体网格。
    void FramePane(FArkRoom& Room, double Y, double Width)
    {
        const double Corner = 0.235;
        const FVector2D Border[] =
        {
            {-Width+Corner,-HalfHeight}, {Width-Corner,-HalfHeight},
            {Width,-HalfHeight+Corner}, {Width,HalfHeight-Corner},
            {Width-Corner,HalfHeight}, {-Width+Corner,HalfHeight},
            {-Width,HalfHeight-Corner}, {-Width,-HalfHeight+Corner}
        };
        const auto Rim = [&](double X, double Inset, int32 Index)
        {
            const FVector2D& P = Border[Index];
            return FVector(X,Y+P.X-FMath::Sign(P.X)*Inset,Sight+P.Y-FMath::Sign(P.Y)*Inset);
        };
        const uint32 Lip = Room.Glow(0x364758,0.89f);
        const uint32 Seal = Room.Glow(0x111c29,0.65f);
        const uint32 Return = Room.Glow(0x1b2b3e,0.75f);
        constexpr int32 Count = UE_ARRAY_COUNT(Border);
        for (int32 I = 0; I < Count; ++I)
        {
            const int32 J = (I+1)%Count;
            Room.Quad(Rim(11.754,-0.03,I),Rim(11.754,-0.03,J),Rim(11.788,0.007,J),Rim(11.788,0.007,I),
                I == 0 ? 0x728795 : Lip);
            Room.Quad(Rim(11.788,0.007,I),Rim(11.788,0.007,J),Rim(11.96,0.036,J),Rim(11.96,0.036,I),
                I == 0 ? Lip : Return);
            Room.Quad(Rim(11.96,0.036,I),Rim(11.96,0.036,J),Rim(11.978,0.078,J),Rim(11.978,0.078,I),Seal);
            Room.Quad(Rim(11.978,0.078,I),Rim(11.978,0.078,J),Rim(12.08,0.078,J),Rim(12.08,0.078,I),Return);
            if (I%2 == 1)
            {
                const FVector A = Rim(11.754,-0.03,I);
                const FVector B = Rim(11.754,-0.03,J);
                Room.Tri(A,B,FVector(A.X,I%4 == 1 ? B.Y : A.Y,I%4 == 1 ? A.Z : B.Z),Lip);
            }
        }
    }

    void Coaming(FArkRoom& Room)
    {
        const uint32 Shadow = Room.Glow(0x203042,0.82f);
        Room.Box({WindowX,0,0.45},{0.45,10,0.9},0x758590);
        Room.Box({WindowX,0,3.97},{0.45,10,0.86},0x465a69);
        Room.Box({11.773,0,3.57},{0.035,9.82,0.10},Shadow);
        Room.Box({11.725,0,0.85},{0.25,9.82,0.086},Shadow);
        Room.Box({11.7,0,0.766},{0.117,9.82,0.054},0x506171);
        Room.Box({11.748,0,0.089},{0.083,9.82,0.178},0x273641);
        FramePane(Room,0,Middle-0.088);
        for (double Side : {-1.,1.})
        {
            Room.Box({WindowX,Side*Middle,Sight},{0.48,0.161,2.68},Shadow);
            Room.Box({WindowX,Side*4.87,Sight},{0.48,0.264,2.68},Shadow);
            FramePane(Room,Side*3.35,1.373);
            Room.Box({11.75,Side*Middle,Sight},{0.025,0.041,2.31},0x526677);
            for (double Z : {1.06,3.38})
            {
                Room.Box({11.743,Side*Middle,Z},{0.056,0.133,0.188},0x465968);
                Room.Box({11.713,Side*Middle,Z},{0.01,0.063,0.027},0x99acaa);
            }
            for (int32 I = 0; I < 3; ++I)
            {
                const double Y = Side*(0.78+1.574*I);
                Room.Box({11.762,Y,0.46},{0.044,1.552,0.544},0x8f9ea2);
                Room.Box({11.736,Y,0.596},{0.032,0.344,0.048},0x435260);
            }
            Room.Box({11.724,Side*1.12,0.202},{0.046,0.171,0.026},Room.Glow(0x88dfd2,0.61f));
        }
        // 防结露风道只在右侧开口。压低亮度，避免把窗台画成第二条地平线。
        Room.Box({11.694,1.05,0.894},{0.137,1.27,0.006},Room.Glow(0x0c1620,0.76f));
        for (int32 I = 0; I < 16; ++I)
        {
            Room.Box({11.694,0.45+0.08*I,0.898},{0.132,0.018,0.011},0x677982);
        }
    }

}

void ArkHydro::BuildWindow(FArkRoom& Room, FRandomStream& Stream)
{
    Coaming(Room);
    Room.Box({28,0,2},{0.2,84,46},Room.Glow(0x060d1e,1.0f));
    for (int32 I = 0; I < 620; ++I)
    {
        const FVector P(26,Stream.FRandRange(-22.f,22.f),Stream.FRandRange(-11.f,14.f));
        const double S = (I%17 == 0) ? 0.054 : 0.031;
        Room.Tri(P,P+FVector(0,S,0),P+FVector(0,0,S),Room.Glow(I%5 == 0 ? 0xffdfbe : 0xb3d7f4,I%17 == 0 ? 1.8f : 0.86f));
    }
    // 未能加载精修资源时，原格与同深度的简版行星一起接管，不在焦点区域留空。
    check(Room.HydroReserve != INDEX_NONE);
    const int32 Index = Room.Current;
    Room.Current = Room.HydroReserve;
    const FRotator View(90,0,0);
    Room.Cylinder(Sea,Radius,0.1,Room.Glow(0x20558b,0.8f),80,View);
    Room.Arc(Sea,Radius,Radius+0.13,0.11,0,360,Room.Glow(0x78cef8,1.1f),80,View);
    Room.Current = Index;
}

void ArkHydro::AddHorizon(UProceduralMeshComponent& Shell, UMaterialInterface& Sky)
{
    // 舱壁不换材质。行星占用舱体的一个独立网格段，行星、星点、远景仍在三个距离上。
    // 预烘云层和大气光，圆盘边缘过渡到与星野相同的底色。无需透明混合。
    constexpr int32 Count = 128;
    constexpr double Edge = 1.099;
    TArray<FVector> Points;
    TArray<int32> Indices;
    TArray<FVector2D> Tex;
    Points.Reserve(Count+1);
    Indices.Reserve(3*Count);
    Tex.Reserve(Count+1);
    Points.Add(Sea*100.);
    Tex.Emplace(0.5,0.5);
    for (int32 I = 0; I < Count; ++I)
    {
        const double Angle = UE_DOUBLE_TWO_PI*I/Count;
        const FVector Ray(0,FMath::Sin(Angle),FMath::Cos(Angle));
        Points.Add((Sea+Ray*Radius*Edge)*100.);
        Tex.Emplace(0.5+0.5*Ray.Y,0.5-0.5*Ray.Z);
        Indices.Append({0,1+(I+1)%Count,1+I});
    }
    Shell.CreateMeshSection(1,Points,Indices,{},Tex,{},{},false);
    Shell.SetMaterial(1,&Sky);
}

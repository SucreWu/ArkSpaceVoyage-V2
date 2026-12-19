#include "ArkInterior.h"

void FArkRoom::BeginMotion(FVector Pivot, FRotator Delta, FVector Offset)
{
    Current = Parts.AddDefaulted();
    FArkPart& Part = Parts[Current];
    Part.Pivot = Pivot;
    Part.Turn = Delta;
    Part.Slide = Offset;
}

void FArkRoom::Block(double X1, double Y1, double X2, double Y2)
{
    FBox2D Box2D(ForceInit);
    Box2D += FVector2D(X1, Y1);
    Box2D += FVector2D(X2, Y2);
    Obstacles.Add(Box2D.ExpandBy(0.25));
}

void FArkRoom::Face(const FVector* Vertices, int32 Count, uint32 Color)
{
    FArkPart& G = Parts[Current];
    const FVector N = FVector::CrossProduct(Vertices[1]-Vertices[0], Vertices[2]-Vertices[0]).GetSafeNormal();
    if (N.IsNearlyZero()) return;
    const FColor RGB(uint8(Color >> 16), uint8(Color >> 8), uint8(Color), 255);
    const FVector2D Shading((Color >> 24) / 32.0, 0.775 + N.Z*0.225 - N.Y*0.075 + N.X*0.055);
    const int32 I = G.Points.Num();
    for (int32 K = 0; K < Count; ++K)
    {
        const FVector& V = Vertices[K];
        G.Points.Add((V - G.Pivot)*100.0);
        G.Normals.Add(N);
        G.Paint.Add(RGB);
        G.Light.Add(Shading);
        G.Plan.Emplace(V.X,V.Y);
        G.Level.Emplace(V.Z, 0.0);
    }
    G.Indices.Append({I,I+2,I+1});
    if (Count == 4) G.Indices.Append({I,I+3,I+2});
}

void FArkRoom::Quad(FVector A, FVector B, FVector C, FVector D, uint32 Color)
{
    const FVector Points[] = {A,B,C,D};
    Face(Points,4,Color);
}

void FArkRoom::Tri(FVector A, FVector B, FVector C, uint32 Color)
{
    const FVector Points[] = {A,B,C};
    Face(Points,3,Color);
}

void FArkRoom::Box(FVector Center, FVector Size, uint32 Color, FRotator Rot)
{
    const FQuat Q = Rot.Quaternion();
    const FVector X = Q.GetAxisX() * (Size.X*0.5);
    const FVector Y = Q.GetAxisY() * (Size.Y*0.5);
    const FVector Z = Q.GetAxisZ() * (Size.Z*0.5);
    const FVector A = Center-X-Y, B = Center+X-Y, C = Center+X+Y, D = Center-X+Y;
    Quad(A+Z,B+Z,C+Z,D+Z,Color);
    Quad(D-Z,C-Z,B-Z,A-Z,Color);
    Quad(A-Z,B-Z,B+Z,A+Z,Color);
    Quad(B-Z,C-Z,C+Z,B+Z,Color);
    Quad(C-Z,D-Z,D+Z,C+Z,Color);
    Quad(D-Z,A-Z,A+Z,D+Z,Color);
}

void FArkRoom::Beam(FVector A, FVector B, double Width, double Height, uint32 Color)
{
    Box((A+B)*0.5,FVector((B-A).Size(),Width,Height),Color,(B-A).Rotation());
}

void FArkRoom::Cylinder(FVector Center, double Radius, double Height, uint32 Color, int32 Sides, FRotator Rot)
{
    Arc(Center,0.0,Radius,Height,0,360,Color,Sides,Rot);
}

void FArkRoom::Arc(FVector Center, double InnerRadius, double OuterRadius, double Height,
                   double StartDeg, double EndDeg, uint32 Color, int32 Steps, FRotator Rot)
{
    if (Steps <= 0) return;
    if (StartDeg > EndDeg) Swap(StartDeg,EndDeg);
    const FQuat Q = Rot.Quaternion();
    const FVector Z = Q.GetAxisZ()*(Height*0.5);
    const auto Radial = [&](double Alpha)
    {
        const double A = FMath::DegreesToRadians(FMath::Lerp(StartDeg,EndDeg,Alpha));
        return Q.GetAxisX()*FMath::Cos(A) + Q.GetAxisY()*FMath::Sin(A);
    };
    FVector Ray = Radial(0.0);
    for (int32 I=1; I<=Steps; ++I)
    {
        const FVector Next = Radial(double(I)/Steps);
        const FVector A = Center+Ray*InnerRadius, B = Center+Ray*OuterRadius;
        const FVector C = Center+Next*OuterRadius, D = Center+Next*InnerRadius;
        Quad(B-Z,C-Z,C+Z,B+Z,Color);
        if (InnerRadius > 0.0)
        {
            Quad(A+Z,B+Z,C+Z,D+Z,Color);
            Quad(D-Z,C-Z,B-Z,A-Z,Color);
            Quad(D-Z,A-Z,A+Z,D+Z,Color);
        }
        else
        {
            Tri(A+Z,B+Z,C+Z,Color);
            Tri(A-Z,C-Z,B-Z,Color);
        }
        if (EndDeg-StartDeg < 359.999)
        {
            if (I == 1) Quad(A-Z,B-Z,B+Z,A+Z,Color);
            if (I == Steps) Quad(C-Z,D-Z,D+Z,C+Z,Color);
        }
        Ray = Next;
    }
}

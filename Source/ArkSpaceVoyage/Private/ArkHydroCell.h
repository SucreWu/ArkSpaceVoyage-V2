#pragma once

#include "CoreMinimal.h"

class AActor;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UProceduralMeshComponent;
struct FStreamableHandle;
struct FArkRoom;
struct FRandomStream;

// 只预取 D08 样板，几何线程不访问 UObject。请求由当前乘梯过程持有。
struct FArkHydroLoad
{
    bool Start();
    bool Waiting() const;
    UMaterialInstanceDynamic* Attach(AActor* Stage, UProceduralMeshComponent& Shell);

private:
    TSharedPtr<FStreamableHandle> Pending;
    double RequestedAt = 0;
};

namespace ArkHydro
{
    // 舰内坐标按米。程序化原格和静态样板共用同一定位，避免接头漂移。
    inline constexpr double CenterX = 2.5;
    inline constexpr double CenterY = 2.38;
    inline constexpr int32 Level = 1;
    inline constexpr double Height(int32 Index) { return 0.56 + Index * 0.84; }

    void BuildWindow(FArkRoom& Room, FRandomStream& Stream);
    void AddHorizon(UProceduralMeshComponent& Shell, UMaterialInterface& Sky);
    void Sample(const FVector& Feet, const FRotator& Look, bool bInstalled);
}


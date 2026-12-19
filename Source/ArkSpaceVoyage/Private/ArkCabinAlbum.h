#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"
#include "Engine/Texture2D.h"
#include "ImageCore.h"
#include "UObject/StrongObjectPtr.h"

class UMaterialInstanceDynamic;
class UProceduralMeshComponent;

// 一次登舰共用一个相册。后台至多解一张，渲染线程只收到当前画框需要的缩略图。
class FArkCabinAlbum
{
public:
    // 三个舱段使用同一照片画幅和绑定顺序，坐标和宽度以米为单位。
    static bool AddFrame(UProceduralMeshComponent* Mesh, TArray<UMaterialInstanceDynamic*>& Frames,
                         const FVector& Center, const FVector& Right, double Width);
    void ReadAlbum();
    void Next();
    void Refresh(const TArray<UMaterialInstanceDynamic*>& Frames);
    void Tick(const TArray<UMaterialInstanceDynamic*>& Frames);

private:
    TArray<FString> Photos;
    int32 Selected = 0;
    TArray<int32> Recent;
    TMap<int32, TStrongObjectPtr<UTexture2D>> Textures;
    TSet<int32> Failed;
    int32 Loading = INDEX_NONE;
    TFuture<FImage> Pending;
};

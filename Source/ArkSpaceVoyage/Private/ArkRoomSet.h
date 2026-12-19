#pragma once

#include "CoreMinimal.h"
#include "ArkCabinStop.h"
#include "ArkSuitStand.h"

class AActor;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
struct FStreamableHandle;

namespace ArkRooms
{
    using EDeck = EArkCabinStop;

    bool Fitted(EDeck Deck);
    const TCHAR* Title(EDeck Deck);
    bool CanStep(EDeck Deck, double X, double Y);
}

// 房间共享舱壁和材质，设备、门扇及其运动状态跟随持有它们的舞台。
struct FArkRoomSet
{
    FArkSuitStand Stand;
    UStaticMeshComponent* Left = nullptr;
    UStaticMeshComponent* Right = nullptr;
    UStaticMeshComponent* Device = nullptr;
    UMaterialInstanceDynamic* Finish = nullptr;
    UMaterialInstanceDynamic* Armor = nullptr;
    UMaterialInstanceDynamic* Sea = nullptr;
    UMaterialInstanceDynamic* Planter = nullptr;
    double Clock = 0.0;
    float LastOpen = -1.f;
    bool bRunning = true;

    void Toggle();
    void SetDay(float Day);
    void Animate(ArkRooms::EDeck Deck, float Dt, float Door);
};

struct FArkRoomLoad
{
    bool Start(ArkRooms::EDeck Deck);
    bool Waiting() const;
    bool Ready() const;
    void Reset();
    bool Attach(AActor& Stage, FArkRoomSet& Parts, TArray<FBox2D>& Blocks);
#if WITH_EDITOR
    bool Preview(AActor& Stage, ArkRooms::EDeck Deck, FArkRoomSet& Parts);
#endif

private:
    TArray<FSoftObjectPath> Paths;
    TSharedPtr<FStreamableHandle> Pending;
    double RequestedAt = 0;
    ArkRooms::EDeck Target = ArkRooms::EDeck::City;
    void List(ArkRooms::EDeck Deck);
};

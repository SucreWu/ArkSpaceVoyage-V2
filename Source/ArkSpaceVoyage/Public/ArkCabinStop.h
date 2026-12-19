#pragma once

#include "CoreMinimal.h"
#include "ArkCabinStop.generated.h"

// 保持既有目的地编号稳定。停用的 1 号不再分派，避免旧的导航请求误入其他房间。
UENUM(BlueprintType)
enum class EArkCabinStop : uint8
{
    City = 0,
    Annex = 2,
    Suit = 3,
    Med = 4,
    Gym = 5,
    Command = 6,
    Vista = 7
};

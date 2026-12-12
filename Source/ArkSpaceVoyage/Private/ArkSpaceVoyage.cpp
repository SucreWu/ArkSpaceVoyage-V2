#include "HAL/IConsoleManager.h"
#include "Logging/LogMacros.h"
#include "Misc/DelayedAutoRegister.h"
#include "Modules/ModuleManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogArkSpaceVoyage, Log, All);

namespace
{
    void SetIntCVarByCode(const TCHAR* Name, int32 Value)
    {
        if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
        {
            CVar->Set(Value, ECVF_SetByCode);
        }
    }

    void SetFloatCVarByCode(const TCHAR* Name, float Value)
    {
        if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
        {
            CVar->Set(Value, ECVF_SetByCode);
        }
    }

    // 默认屏幕原生物理分辨率 + 全项最高画质（零 DeviceProfile/Scalability 额外配置文件，以 ECVF_SetByCode 覆盖引擎默认 720p/TAA 降级）
    void ApplyNativeResolutionAndMaxQuality()
    {
        // 1. 先设全项最高可伸缩画质档（Epic = 3）
        SetIntCVarByCode(TEXT("sg.ViewDistanceQuality"), 3);
        SetIntCVarByCode(TEXT("sg.AntiAliasingQuality"), 3);
        SetIntCVarByCode(TEXT("sg.ShadowQuality"), 3);
        SetIntCVarByCode(TEXT("sg.PostProcessQuality"), 3);
        SetIntCVarByCode(TEXT("sg.TextureQuality"), 3);
        SetIntCVarByCode(TEXT("sg.EffectsQuality"), 3);

        // 2. 再强制锁定屏幕原生分辨率（0 = Native）与移动端硬件 4x MSAA / 16x 各向异性 / 锐化 Mip / 全量驻留（禁止 TAA 涂抹）
        SetFloatCVarByCode(TEXT("r.MobileContentScaleFactor"), 0.0f);
        SetIntCVarByCode(TEXT("r.Mobile.AntiAliasing"), 3);
        SetIntCVarByCode(TEXT("r.MSAACount"), 4);
        SetIntCVarByCode(TEXT("r.MaxAnisotropy"), 16);
        SetFloatCVarByCode(TEXT("r.MipMapLODBias"), -0.5f);
        SetIntCVarByCode(TEXT("r.Streaming.MipBias"), 0);
        SetIntCVarByCode(TEXT("r.Streaming.PoolSize"), 1024);
        SetIntCVarByCode(TEXT("r.Streaming.FullyLoadUsedTextures"), 1);
        SetFloatCVarByCode(TEXT("r.ViewDistanceScale"), 2.5f);
    }

    // 钩子 1：IniSystemReady 在 InitializeCVarsForActiveDeviceProfile() 与 FPlatformApplicationMisc::Init() 之前执行！
    // 以 ECVF_SetByCode 抢先锁死 r.MobileContentScaleFactor=0，彻底杜绝引擎内置 BaseDeviceProfiles 的 1.0(720p) 抢跑建窗！
    FDelayedAutoRegisterHelper GArkNativeMaxQualityIniReady(
        EDelayedRegisterRunPhase::IniSystemReady,
        []()
        {
            ApplyNativeResolutionAndMaxQuality();
            UE_LOG(LogArkSpaceVoyage, Display, TEXT("IniSystemReady 已抢先锁死屏幕原生分辨率(CSF=0)与 4x MSAA 最高画质"));
        });

    // 钩子 2：PreRHIInit 二次兜底，确保进入 RHI/Vulkan 表面创建时参数仍为 100% 原生分辨率与最高清晰度
    FDelayedAutoRegisterHelper GArkNativeMaxQualityPreRHI(
        EDelayedRegisterRunPhase::PreRHIInit,
        []()
        {
            ApplyNativeResolutionAndMaxQuality();
            UE_LOG(LogArkSpaceVoyage, Display, TEXT("PreRHIInit 二次确认屏幕原生分辨率与全项最高画质"));
        });
}

class FArkSpaceVoyageModule final : public FDefaultGameModuleImpl
{
public:
    void StartupModule() override
    {
        FDefaultGameModuleImpl::StartupModule();
        ApplyNativeResolutionAndMaxQuality();
        UE_LOG(LogArkSpaceVoyage, Display, TEXT("月舰原生游戏模块已启动（默认原生分辨率 + 最高画质）"));
    }
};

IMPLEMENT_PRIMARY_GAME_MODULE(FArkSpaceVoyageModule, ArkSpaceVoyage, "ArkSpaceVoyage");

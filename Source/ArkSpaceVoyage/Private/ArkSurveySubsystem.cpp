#include "ArkSurveySubsystem.h"

#include "ArkCameraPawn.h"
#include "ArkSavePaths.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CoreDelegates.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/Archive.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"

namespace
{
    constexpr int32 ReplayLimit = 64;

    FString PhotoName(const FArkPhotoReplayRecord& Record)
    {
        // 名称倒序即拍摄倒序，与系统时钟、同秒连拍及随机编号无关。
        return FString::Printf(TEXT("ArkPhoto_v2_%010d_%s.png"), Record.Sequence, *Record.PhotoId);
    }

    FString PhotoPath(const FArkPhotoReplayRecord& Record, bool bStaged)
    {
        return FPaths::ProjectSavedDir() / TEXT("Screenshots")
            / (bStaged ? TEXT("Pending_") + Record.ImageName : Record.ImageName);
    }

    bool HasCompletePng(const FString& Path)
    {
        // UE 截图处理回调没有成功标志。检查签名及末尾的完整结束块，不在游戏线程再次解码原图。
        static constexpr uint8 Header[] = {137, 80, 78, 71, 13, 10, 26, 10};
        static constexpr uint8 Trailer[] = {0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130};
        TUniquePtr<FArchive> File(IFileManager::Get().CreateFileReader(*Path));
        if (!File || File->TotalSize() < 57)
        {
            return false;
        }
        uint8 Start[sizeof(Header)];
        uint8 End[sizeof(Trailer)];
        File->Serialize(Start, sizeof(Start));
        File->Seek(File->TotalSize() - sizeof(End));
        File->Serialize(End, sizeof(End));
        return !File->IsError() && FMemory::Memcmp(Start, Header, sizeof(Start)) == 0
            && FMemory::Memcmp(End, Trailer, sizeof(End)) == 0;
    }

    bool RenamePhoto(const FArkPhotoReplayRecord& Record)
    {
        return IFileManager::Get().Move(*PhotoPath(Record, false), *PhotoPath(Record, true), false, false, false, true);
    }

    int32 ResolutionPercentForPreset(EArkResolutionPreset Preset)
    {
        switch (Preset)
        {
        case EArkResolutionPreset::Native100: return 100;
        case EArkResolutionPreset::High85: return 85;
        case EArkResolutionPreset::Standard75: return 75;
        case EArkResolutionPreset::Saver60: return 60;
        default: return 100;
        }
    }

    const TCHAR* ResolutionNameForPreset(EArkResolutionPreset Preset)
    {
        switch (Preset)
        {
        case EArkResolutionPreset::Native100: return TEXT("原生 100%");
        case EArkResolutionPreset::High85: return TEXT("超清 85%");
        case EArkResolutionPreset::Standard75: return TEXT("标准 75%");
        case EArkResolutionPreset::Saver60: return TEXT("省电 60%");
        default: return TEXT("原生 100%");
        }
    }
}

void UArkSurveySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    LoadArchiveFromDisk();
    ApplyMaxQualityAndResolution();
    FCoreDelegates::ApplicationWillEnterBackgroundDelegate.AddUObject(this, &UArkSurveySubsystem::InterruptPhoto);
}

void UArkSurveySubsystem::Deinitialize()
{
    FCoreDelegates::ApplicationWillEnterBackgroundDelegate.RemoveAll(this);
    InterruptPhoto();
    Super::Deinitialize();
}

void UArkSurveySubsystem::ApplyMaxQualityAndResolution()
{
    auto SetInt = [](const TCHAR* Name, int32 Val)
    {
        if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
        {
            CVar->Set(Val, ECVF_SetByCode);
        }
    };
    auto SetFloat = [](const TCHAR* Name, float Val, EConsoleVariableFlags Flags = ECVF_SetByCode)
    {
        if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
        {
            CVar->Set(Val, Flags);
        }
    };

    SetInt(TEXT("sg.ViewDistanceQuality"), 3);
    SetInt(TEXT("sg.AntiAliasingQuality"), 3);
    SetInt(TEXT("sg.ShadowQuality"), 3);
    SetInt(TEXT("sg.PostProcessQuality"), 3);
    SetInt(TEXT("sg.TextureQuality"), 3);
    SetInt(TEXT("sg.EffectsQuality"), 3);

    SetFloat(TEXT("r.MobileContentScaleFactor"), 0.0f, ECVF_SetByCode);
    SetInt(TEXT("r.Mobile.AntiAliasing"), 3);
    SetInt(TEXT("r.MSAACount"), 4);
    SetInt(TEXT("r.MaxAnisotropy"), 16);
    SetFloat(TEXT("r.MipMapLODBias"), -0.5f, ECVF_SetByCode);
    SetInt(TEXT("r.Streaming.MipBias"), 0);
    SetInt(TEXT("r.Streaming.PoolSize"), 1024);
    SetInt(TEXT("r.Streaming.FullyLoadUsedTextures"), 1);
    SetFloat(TEXT("r.ViewDistanceScale"), 2.5f, ECVF_SetByCode);

    const float ScreenPct = static_cast<float>(ResolutionPercentForPreset(ResolutionPreset));
    SetFloat(TEXT("r.ScreenPercentage"), ScreenPct, ECVF_SetByGameOverride);
    SetFloat(TEXT("r.SecondaryScreenPercentage.GameViewport"), 100.0f, ECVF_SetByGameOverride);
}

int32 UArkSurveySubsystem::GetResolutionPercent() const
{
    return ResolutionPercentForPreset(ResolutionPreset);
}

FString UArkSurveySubsystem::GetResolutionDisplayLabel() const
{
    const int32 Pct = ResolutionPercentForPreset(ResolutionPreset);
    const TCHAR* Tier = ResolutionNameForPreset(ResolutionPreset);
    if (GEngine && GEngine->GameViewport)
    {
        FVector2D Size = FVector2D::ZeroVector;
        GEngine->GameViewport->GetViewportSize(Size);
        if (Size.X > 100.0f && Size.Y > 100.0f)
        {
            const int32 RenderW = FMath::RoundToInt(Size.X * Pct / 100.0f);
            const int32 RenderH = FMath::RoundToInt(Size.Y * Pct / 100.0f);
            return FString::Printf(TEXT("%s (%d×%d)"), Tier, RenderW, RenderH);
        }
    }
    return FString(Tier);
}

EArkResolutionPreset UArkSurveySubsystem::CycleResolutionPreset()
{
    const int32 Next = (static_cast<int32>(ResolutionPreset) + 1) % 4;
    SetResolutionPreset(static_cast<EArkResolutionPreset>(Next));
    return ResolutionPreset;
}

void UArkSurveySubsystem::SetResolutionPreset(EArkResolutionPreset NewPreset)
{
    ResolutionPreset = NewPreset;
    ApplyMaxQualityAndResolution();
    SaveArchiveToDisk();
}

bool UArkSurveySubsystem::CanTakePhoto() const
{
    return !PendingPhoto.IsSet() && !FScreenshotRequest::IsScreenshotRequested();
}

void UArkSurveySubsystem::RequestPhoto(FArkPhotoCapture&& Capture)
{
    FArkPhotoReplayRecord& Record = Capture.Record;
    if (Record.bSaturnRingDiscovery)
    {
        bSaturnRingDiscovered = true;
        PhotographedSolarBodies.Add(EArkSolarBody::S10_Saturn);
    }

    Record.PhotoId = FGuid::NewGuid().ToString(EGuidFormats::Digits);
    Record.Sequence = ++LastSequence;
    Record.ImageName = PhotoName(Record);
    const FString Staged = PhotoPath(Record, true);
    Capture.RequestedAt = FPlatformTime::Seconds();
    PendingPhoto.Emplace(MoveTemp(Capture));
    if (!IFileManager::Get().MakeDirectory(*FPaths::GetPath(Staged), true))
    {
        FinishPhoto(false);
        return;
    }
    FScreenshotRequest::OnScreenshotRequestProcessed().AddUObject(this, &UArkSurveySubsystem::OnScreenshotProcessed);
    FScreenshotRequest::RequestScreenshot(Staged, false, false);
}

void UArkSurveySubsystem::InterruptPhoto()
{
    if (!PendingPhoto.IsSet())
    {
        return;
    }
    // 只取消本次快门，不能清掉玩家或验收工具另行请求的截屏。
    if (FScreenshotRequest::GetFilename() == PhotoPath(PendingPhoto->Record, true))
    {
        FScreenshotRequest::Reset();
        GAreScreenMessagesEnabled = GScreenMessagesRestoreState;
    }
    FinishPhoto(true);
}

void UArkSurveySubsystem::OnScreenshotProcessed()
{
    FinishPhoto(false);
}

void UArkSurveySubsystem::FinishPhoto(bool bInterrupted)
{
    const double ProcessedAt = FPlatformTime::Seconds();
    FScreenshotRequest::OnScreenshotRequestProcessed().RemoveAll(this);
    FArkPhotoCapture Capture = MoveTemp(PendingPhoto.GetValue());
    PendingPhoto.Reset();
    const FArkPhotoReplayRecord& Record = Capture.Record;
    const FString Staged = PhotoPath(Record, true);
    const bool bImageReady = !bInterrupted && HasCompletePng(Staged);

    // 课题和发现按取景时的判定保存。只有已写完的图片才允许占用星碑的机位名额。
    TOptional<FArkPhotoReplayRecord> Evicted;
    if (bImageReady)
    {
        if (PhotoArchive.Num() == ReplayLimit)
        {
            Evicted.Emplace(PhotoArchive.Pop(EAllowShrinking::No));
        }
        PhotoArchive.Insert(Record, 0);
    }
    bool bSaved = SaveArchiveToDisk();
    const bool bPublished = bImageReady && bSaved && RenamePhoto(Record);
    if (!bPublished)
    {
        if (bImageReady)
        {
            PhotoArchive.RemoveAt(0, 1, EAllowShrinking::No);
            if (Evicted.IsSet())
            {
                PhotoArchive.Add(MoveTemp(Evicted.GetValue()));
            }
            if (bSaved)
            {
                bSaved = SaveArchiveToDisk();
            }
        }
        IFileManager::Get().Delete(*Staged);
        Capture.SetMessage(!bSaved ? TEXT("星碑存档失败，照片未收录。请检查可用空间后重试")
            : bInterrupted ? TEXT("拍摄中断，勘察进度已保存，请重新拍照")
            : TEXT("照片写入失败，勘察进度已保存，请检查可用空间"), false, 4.0f);
    }
    UE_LOG(LogTemp, Display, TEXT("航行拍摄 序号=%d 编号=%s 图片=%d 存档=%d 中断=%d 截图等待=%.2f毫秒 核验与存档=%.2f毫秒"),
        Record.Sequence, *Record.PhotoId, bPublished, bSaved, bInterrupted,
        (ProcessedAt - Capture.RequestedAt) * 1000.0, (FPlatformTime::Seconds() - ProcessedAt) * 1000.0);
    if (AArkCameraPawn* Camera = Capture.Camera.Get())
    {
        Camera->ShowHudToast(Capture.Message, Capture.bSuccess, Capture.Duration);
    }
}

void UArkSurveySubsystem::MarkSectorCompleted(EArkSectorKind Sector)
{
    if (Sector != EArkSectorKind::Unknown)
    {
        CompletedSectors.Add(Sector);
        if (Sector == EArkSectorKind::LunarRidge_E06)
        {
            PhotographedSolarBodies.Add(EArkSolarBody::S05_Moon);
        }
        else if (Sector == EArkSectorKind::SaturnIce_K09)
        {
            PhotographedSolarBodies.Add(EArkSolarBody::S10_Saturn);
        }
    }
}

bool UArkSurveySubsystem::IsSectorCompleted(EArkSectorKind Sector) const
{
    return CompletedSectors.Contains(Sector);
}

void UArkSurveySubsystem::MarkSolarBodyPhotographed(EArkSolarBody Body)
{
    if (Body != EArkSolarBody::S00_Overview)
    {
        PhotographedSolarBodies.Add(Body);
    }
}

bool UArkSurveySubsystem::IsSolarBodyPhotographed(EArkSolarBody Body) const
{
    return PhotographedSolarBodies.Contains(Body);
}

void UArkSurveySubsystem::MarkGalacticBodyPhotographed(EArkGalacticBody Body)
{
    PhotographedGalacticBodies.Add(Body);
}

bool UArkSurveySubsystem::IsGalacticBodyPhotographed(EArkGalacticBody Body) const
{
    return PhotographedGalacticBodies.Contains(Body);
}

void UArkSurveySubsystem::MarkG02BaselineCompleted()
{
    bG02BaselineCompleted = true;
    PhotographedGalacticBodies.Add(EArkGalacticBody::G02_Sirius);
}

void UArkSurveySubsystem::MarkExtragalacticBodyPhotographed(EArkExtragalacticBody Body)
{
    PhotographedExtragalacticBodies.Add(Body);
}

bool UArkSurveySubsystem::IsExtragalacticBodyPhotographed(EArkExtragalacticBody Body) const
{
    return PhotographedExtragalacticBodies.Contains(Body);
}

void UArkSurveySubsystem::QueueReplayRecord(int32 ArchiveIndex)
{
    if (!PhotoArchive.IsValidIndex(ArchiveIndex))
    {
        return;
    }
    PendingReplay = PhotoArchive[ArchiveIndex];
    bHasPendingReplay = true;
}

bool UArkSurveySubsystem::ConsumePendingReplay(FArkPhotoReplayRecord& OutRecord)
{
    if (!bHasPendingReplay)
    {
        return false;
    }
    OutRecord = PendingReplay;
    bHasPendingReplay = false;
    return true;
}

FString UArkSurveySubsystem::GetMapPathForSector(EArkSectorKind Sector)
{
    switch (Sector)
    {
    case EArkSectorKind::Mooring_E04: return TEXT("/Game/Voyage/Maps/E04_Mooring");
    case EArkSectorKind::LunarRidge_E06: return TEXT("/Game/Voyage/Maps/E06_Ridge");
    case EArkSectorKind::SaturnIce_K09: return TEXT("/Game/Voyage/Maps/K09_IceField");
    case EArkSectorKind::RigCheck_V7: return TEXT("/Game/Voyage/Maps/M0_RigCheck");
    case EArkSectorKind::SolarSystem_Cruise: return TEXT("/Game/Voyage/Maps/SolarSystem_Cruise");
    case EArkSectorKind::Galactic_Cruise: return TEXT("/Game/Voyage/Maps/Galactic_Cruise");
    case EArkSectorKind::Extragalactic_Cruise: return TEXT("/Game/Voyage/Maps/Extragalactic_Cruise");
    case EArkSectorKind::TitanRadar_S15: return TEXT("/Game/Voyage/Maps/S15_TitanRadar");
    case EArkSectorKind::OrionRelay_G04: return TEXT("/Game/Voyage/Maps/G04_OrionRelay");
    case EArkSectorKind::Lensing_X09: return TEXT("/Game/Voyage/Maps/X09_Lensing");
    default: return TEXT("/Game/Voyage/Maps/E04_Mooring");
    }
}

FString UArkSurveySubsystem::GetDisplayNameForSector(EArkSectorKind Sector)
{
    switch (Sector)
    {
    case EArkSectorKind::Mooring_E04: return TEXT("E04 近地母港");
    case EArkSectorKind::LunarRidge_E06: return TEXT("E06 月面视差 (P1)");
    case EArkSectorKind::SaturnIce_K09: return TEXT("K09 土星裂冰 (P2)");
    case EArkSectorKind::RigCheck_V7: return TEXT("V7 活动机构");
    case EArkSectorKind::SolarSystem_Cruise: return TEXT("太阳系巡航");
    case EArkSectorKind::Galactic_Cruise: return TEXT("银河系巡航");
    case EArkSectorKind::Extragalactic_Cruise: return TEXT("河外星系巡航");
    case EArkSectorKind::TitanRadar_S15: return TEXT("S15 土卫六雷达 (P3)");
    case EArkSectorKind::OrionRelay_G04: return TEXT("G04 猎户座布网 (P4)");
    case EArkSectorKind::Lensing_X09: return TEXT("X09 引力透镜 (P5)");
    default: return TEXT("深空航区");
    }
}

EArkSectorKind UArkSurveySubsystem::DetectSectorFromMapName(const FString& MapName)
{
    if (MapName.Contains(TEXT("E04_Mooring"))) return EArkSectorKind::Mooring_E04;
    if (MapName.Contains(TEXT("E06_Ridge"))) return EArkSectorKind::LunarRidge_E06;
    if (MapName.Contains(TEXT("K09_IceField"))) return EArkSectorKind::SaturnIce_K09;
    if (MapName.Contains(TEXT("M0_RigCheck"))) return EArkSectorKind::RigCheck_V7;
    if (MapName.Contains(TEXT("SolarSystem_Cruise"))) return EArkSectorKind::SolarSystem_Cruise;
    if (MapName.Contains(TEXT("Extragalactic_Cruise"))) return EArkSectorKind::Extragalactic_Cruise;
    if (MapName.Contains(TEXT("Galactic_Cruise"))) return EArkSectorKind::Galactic_Cruise;
    if (MapName.Contains(TEXT("S15_TitanRadar"))) return EArkSectorKind::TitanRadar_S15;
    if (MapName.Contains(TEXT("G04_OrionRelay"))) return EArkSectorKind::OrionRelay_G04;
    if (MapName.Contains(TEXT("X09_Lensing"))) return EArkSectorKind::Lensing_X09;
    return EArkSectorKind::Unknown;
}

FString UArkSurveySubsystem::GetSolarBodyCode(EArkSolarBody Body)
{
    if (Body == EArkSolarBody::S00_Overview)
    {
        return TEXT("全景");
    }
    const int32 Idx = FMath::Clamp(static_cast<int32>(Body), 0, 15) + 1;
    return FString::Printf(TEXT("S%02d"), Idx);
}

FString UArkSurveySubsystem::GetSolarBodyName(EArkSolarBody Body)
{
    switch (Body)
    {
    case EArkSolarBody::S00_Overview: return TEXT("太阳系八大行星总览");
    case EArkSolarBody::S01_Sun: return TEXT("太阳");
    case EArkSolarBody::S02_Mercury: return TEXT("水星");
    case EArkSolarBody::S03_Venus: return TEXT("金星");
    case EArkSolarBody::S04_Earth: return TEXT("地球");
    case EArkSolarBody::S05_Moon: return TEXT("月球");
    case EArkSolarBody::S06_Mars: return TEXT("火星");
    case EArkSolarBody::S07_Jupiter: return TEXT("木星");
    case EArkSolarBody::S08_Io: return TEXT("木卫一");
    case EArkSolarBody::S09_Europa: return TEXT("木卫二");
    case EArkSolarBody::S10_Saturn: return TEXT("土星");
    case EArkSolarBody::S11_Uranus: return TEXT("天王星");
    case EArkSolarBody::S12_Neptune: return TEXT("海王星");
    case EArkSolarBody::S13_Triton: return TEXT("海卫一");
    case EArkSolarBody::S14_Enceladus: return TEXT("土卫二");
    case EArkSolarBody::S15_Titan: return TEXT("土卫六");
    case EArkSolarBody::S16_Pluto: return TEXT("冥王星");
    default: return TEXT("太阳系天体");
    }
}

FString UArkSurveySubsystem::GetSolarBodyFact(EArkSolarBody Body)
{
    switch (Body)
    {
    case EArkSolarBody::S00_Overview: return TEXT("太阳 + 八大行星同框全景 · 点击上方行星名一键跃迁至近地低轨");
    case EArkSolarBody::S01_Sun: return TEXT("G2V 黄矮星 · 直径 139.2 万 km · SDO 171Å 极紫外日冕活跃区");
    case EArkSolarBody::S02_Mercury: return TEXT("类地行星 · 直径 4,879 km · 卡洛里斯盆地与冷缩断崖");
    case EArkSolarBody::S03_Venus: return TEXT("类地行星 · 直径 12,104 km · 浓密硫酸云顶超旋环流");
    case EArkSolarBody::S04_Earth: return TEXT("人类母星 · 直径 12,742 km · 液态海洋镜面与瑞利蓝大气");
    case EArkSolarBody::S05_Moon: return TEXT("地球卫星 · 直径 3,474 km · 哥白尼辐射纹陨坑与玄武岩月海");
    case EArkSolarBody::S06_Mars: return TEXT("红色行星 · 直径 6,779 km · 水手谷裂谷系与极地干冰冠");
    case EArkSolarBody::S07_Jupiter: return TEXT("气态巨行星 · 直径 139,820 km · 大红斑反气旋与赤道云带");
    case EArkSolarBody::S08_Io: return TEXT("伽利略卫星 · 直径 3,643 km · 太阳系最剧烈的潮汐硫火山");
    case EArkSolarBody::S09_Europa: return TEXT("冰壳卫星 · 直径 3,121 km · 纵横暗红冰裂与冰下咸水海洋");
    case EArkSolarBody::S10_Saturn: return TEXT("带环巨行星 · 直径 116,460 km · 卡西尼缝与水冰主环系");
    case EArkSolarBody::S11_Uranus: return TEXT("冰巨星 · 直径 50,724 km · 98° 极倾侧躺自转与十道窄暗环");
    case EArkSolarBody::S12_Neptune: return TEXT("冰巨星 · 直径 49,244 km · 蔚蓝甲烷深层大气与超音速风暴");
    case EArkSolarBody::S13_Triton: return TEXT("逆行冰卫星 · 直径 2,707 km · 哈密瓜地形与液氮冰喷泉");
    case EArkSolarBody::S14_Enceladus: return TEXT("冰羽流卫星 · 直径 504 km · 南极虎纹裂隙向 E 环喷射水冰羽流");
    case EArkSolarBody::S15_Titan: return TEXT("浓霾卫星 · 直径 5,150 km · 金橙有机气溶胶与极地液态甲烷湖");
    case EArkSolarBody::S16_Pluto: return TEXT("柯伊伯带矮行星 · 直径 2,377 km · 斯普特尼克心形固态氮冰原");
    default: return TEXT("太阳系深空巡航目标");
    }
}

FString UArkSurveySubsystem::GetGalacticBodyCode(EArkGalacticBody Body)
{
    const int32 Idx = FMath::Clamp(static_cast<int32>(Body), 0, 11) + 1;
    return FString::Printf(TEXT("G%02d"), Idx);
}

FString UArkSurveySubsystem::GetGalacticBodyName(EArkGalacticBody Body)
{
    switch (Body)
    {
    case EArkGalacticBody::G01_Proxima: return TEXT("比邻星系统");
    case EArkGalacticBody::G02_Sirius: return TEXT("天狼双星");
    case EArkGalacticBody::G03_Pleiades: return TEXT("昴星团 M45");
    case EArkGalacticBody::G04_OrionM42: return TEXT("猎户座 M42");
    case EArkGalacticBody::G05_CrabM1: return TEXT("蟹状星云 M1");
    case EArkGalacticBody::G06_RingM57: return TEXT("环状星云 M57");
    case EArkGalacticBody::G07_M13: return TEXT("武仙座 M13");
    case EArkGalacticBody::G08_Pillars: return TEXT("创生之柱 M16");
    case EArkGalacticBody::G09_Horsehead: return TEXT("马头星云 B33");
    case EArkGalacticBody::G10_Homunculus: return TEXT("人像星云");
    case EArkGalacticBody::G11_HLTau: return TEXT("金牛座 HL");
    case EArkGalacticBody::G12_SgrA: return TEXT("人马座 A*");
    default: return TEXT("银河奇观");
    }
}

FString UArkSurveySubsystem::GetGalacticBodyFact(EArkGalacticBody Body)
{
    switch (Body)
    {
    case EArkGalacticBody::G01_Proxima: return TEXT("距太阳 4.24 光年 · 红矮星与宜居带岩质行星比邻星 b");
    case EArkGalacticBody::G02_Sirius: return TEXT("距太阳 8.60 光年 · 压低曝光分离白矮星 B 并双基线交会定位");
    case EArkGalacticBody::G03_Pleiades: return TEXT("距太阳 444 光年 · 七姊妹年轻蓝巨星疏散星团与 IC349 反射尘丝");
    case EArkGalacticBody::G04_OrionM42: return TEXT("距太阳 1,344 光年 · 猎户座大星云恒星育婴室（Hubble 实拍）");
    case EArkGalacticBody::G05_CrabM1: return TEXT("距太阳 6,500 光年 · 1054 年客星超新星遗迹与脉冲星丝网（JWST）");
    case EArkGalacticBody::G06_RingM57: return TEXT("距太阳 2,567 光年 · 晚期类太阳恒星抛射的行星状星云（JWST）");
    case EArkGalacticBody::G07_M13: return TEXT("距太阳 22,200 光年 · 汇聚数十万颗古老恒星的武仙座球状星团");
    case EArkGalacticBody::G08_Pillars: return TEXT("距太阳 6,500 光年 · 鹰状星云三座数光年高的冷分子尘柱（JWST）");
    case EArkGalacticBody::G09_Horsehead: return TEXT("距太阳 1,375 光年 · 巴纳德 33 致密暗尘墙与电离氢背光幕");
    case EArkGalacticBody::G10_Homunculus: return TEXT("距太阳 7,500 光年 · 海山二大爆发形成的对称双瓣抛射壳");
    case EArkGalacticBody::G11_HLTau: return TEXT("距太阳 450 光年 · 年轻原恒星周围被行星清扫出暗隙的原行星尘盘");
    case EArkGalacticBody::G12_SgrA: return TEXT("距太阳 26,670 光年 · 430 万倍太阳质量的银河系中心超大质量黑洞");
    default: return TEXT("银河系深空巡航奇观");
    }
}

FString UArkSurveySubsystem::GetExtragalacticBodyCode(EArkExtragalacticBody Body)
{
    switch (Body)
    {
    case EArkExtragalacticBody::X01_Andromeda: return TEXT("X01");
    case EArkExtragalacticBody::X02_Whirlpool: return TEXT("X02");
    case EArkExtragalacticBody::X03_Needle: return TEXT("X03");
    case EArkExtragalacticBody::X04_CigarM82: return TEXT("X04");
    case EArkExtragalacticBody::X05_LMC: return TEXT("X05");
    case EArkExtragalacticBody::X06_Antennae: return TEXT("X06");
    case EArkExtragalacticBody::X07_CentaurusA: return TEXT("X07");
    case EArkExtragalacticBody::X09_SMACS0723: return TEXT("X09");
    default: return TEXT("X01");
    }
}

FString UArkSurveySubsystem::GetExtragalacticBodyName(EArkExtragalacticBody Body)
{
    switch (Body)
    {
    case EArkExtragalacticBody::X01_Andromeda: return TEXT("仙女座星系 M31");
    case EArkExtragalacticBody::X02_Whirlpool: return TEXT("涡状星系 M51");
    case EArkExtragalacticBody::X03_Needle: return TEXT("针状星系 NGC4565");
    case EArkExtragalacticBody::X04_CigarM82: return TEXT("雪茄星系 M82");
    case EArkExtragalacticBody::X05_LMC: return TEXT("大麦哲伦云");
    case EArkExtragalacticBody::X06_Antennae: return TEXT("触须星系");
    case EArkExtragalacticBody::X07_CentaurusA: return TEXT("半人马座 A");
    case EArkExtragalacticBody::X09_SMACS0723: return TEXT("SMACS 0723 星系团");
    default: return TEXT("河外星系");
    }
}

FString UArkSurveySubsystem::GetExtragalacticBodyFact(EArkExtragalacticBody Body)
{
    switch (Body)
    {
    case EArkExtragalacticBody::X01_Andromeda: return TEXT("距地球 254 万光年 · 本星系群最大螺旋星系，万亿恒星旋臂");
    case EArkExtragalacticBody::X02_Whirlpool: return TEXT("距地球 2,300 万光年 · 经典宏设计双旋臂与伴星系 NGC 5195 潮汐桥");
    case EArkExtragalacticBody::X03_Needle: return TEXT("距地球 4,000 万光年 · 极致侧向薄银盘与贯穿中央核球的暗尘带");
    case EArkExtragalacticBody::X04_CigarM82: return TEXT("距地球 1,200 万光年 · 剧烈星暴星系与垂直银盘喷涌的炽红双极超风");
    case EArkExtragalacticBody::X05_LMC: return TEXT("距地球 16.3 万光年 · 银河系最大伴星系与璀璨的蜘蛛星云恒星育婴室");
    case EArkExtragalacticBody::X06_Antennae: return TEXT("距地球 4,500 万光年 · NGC 4038/4039 双星系激烈碰撞并甩出漫长潮汐尾");
    case EArkExtragalacticBody::X07_CentaurusA: return TEXT("距地球 1,300 万光年 · 最近活跃射电星系，中央暗尘带与相对论双极喷流");
    case EArkExtragalacticBody::X09_SMACS0723: return TEXT("距地球 46 亿光年 · JWST 首幅深场引力透镜星系团与百亿光年遥远星系弧");
    default: return TEXT("河外深空星系奇观");
    }
}

FString UArkSurveySubsystem::GetArchiveFilePath() const
{
    return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("StarStele"), TEXT("Archive.json"));
}

bool UArkSurveySubsystem::SaveArchiveToDisk() const
{
    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    Root->SetNumberField(TEXT("last_sequence"), LastSequence);
    Root->SetNumberField(TEXT("resolution_preset"), static_cast<int32>(ResolutionPreset));
    Root->SetBoolField(TEXT("saturn_ring_discovered"), bSaturnRingDiscovered);

    TArray<TSharedPtr<FJsonValue>> CompletedArray;
    for (EArkSectorKind Sector : CompletedSectors)
    {
        CompletedArray.Add(MakeShared<FJsonValueNumber>(static_cast<int32>(Sector)));
    }
    Root->SetArrayField(TEXT("completed"), CompletedArray);

    TArray<TSharedPtr<FJsonValue>> SolarArray;
    for (EArkSolarBody Body : PhotographedSolarBodies)
    {
        SolarArray.Add(MakeShared<FJsonValueNumber>(static_cast<int32>(Body)));
    }
    Root->SetArrayField(TEXT("solar_visited"), SolarArray);

    TArray<TSharedPtr<FJsonValue>> GalacticArray;
    for (EArkGalacticBody Body : PhotographedGalacticBodies)
    {
        GalacticArray.Add(MakeShared<FJsonValueNumber>(static_cast<int32>(Body)));
    }
    Root->SetArrayField(TEXT("galactic_visited"), GalacticArray);
    Root->SetBoolField(TEXT("g02_completed"), bG02BaselineCompleted);

    TArray<TSharedPtr<FJsonValue>> ExtraArray;
    for (EArkExtragalacticBody Body : PhotographedExtragalacticBodies)
    {
        ExtraArray.Add(MakeShared<FJsonValueNumber>(static_cast<int32>(Body)));
    }
    Root->SetArrayField(TEXT("extragalactic_visited"), ExtraArray);

    TArray<TSharedPtr<FJsonValue>> PhotosArray;
    for (const FArkPhotoReplayRecord& R : PhotoArchive)
    {
        TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
        if (!R.PhotoId.IsEmpty())
        {
            Obj->SetStringField(TEXT("photo_id"), R.PhotoId);
            Obj->SetNumberField(TEXT("sequence"), R.Sequence);
            Obj->SetStringField(TEXT("image"), R.ImageName);
        }
        Obj->SetStringField(TEXT("map"), R.SectorMapPath);
        Obj->SetStringField(TEXT("label"), R.SectorLabel);
        Obj->SetStringField(TEXT("time"), R.TimestampText);
        Obj->SetStringField(TEXT("summary"), R.SummaryText);
        Obj->SetNumberField(TEXT("mode"), static_cast<int32>(R.CameraMode));
        Obj->SetNumberField(TEXT("lx"), R.CameraLocation.X);
        Obj->SetNumberField(TEXT("ly"), R.CameraLocation.Y);
        Obj->SetNumberField(TEXT("lz"), R.CameraLocation.Z);
        Obj->SetNumberField(TEXT("rp"), R.CameraRotation.Pitch);
        Obj->SetNumberField(TEXT("ry"), R.CameraRotation.Yaw);
        Obj->SetNumberField(TEXT("rr"), R.CameraRotation.Roll);
        Obj->SetNumberField(TEXT("fx"), R.OrbitFocus.X);
        Obj->SetNumberField(TEXT("fy"), R.OrbitFocus.Y);
        Obj->SetNumberField(TEXT("fz"), R.OrbitFocus.Z);
        Obj->SetNumberField(TEXT("dist"), R.OrbitDistance);
        Obj->SetNumberField(TEXT("oyaw"), R.OrbitYaw);
        Obj->SetNumberField(TEXT("opitch"), R.OrbitPitch);
        Obj->SetNumberField(TEXT("focal"), R.FocalLengthMm);
        Obj->SetNumberField(TEXT("fov"), R.FOVDeg);
        Obj->SetNumberField(TEXT("band"), static_cast<int32>(R.Waveband));
        Obj->SetNumberField(TEXT("ev"), R.ExposureEV);
        Obj->SetNumberField(TEXT("sky"), R.StarfieldBrightness);
        Obj->SetNumberField(TEXT("hab"), R.HabitatLightIntensity);
        Obj->SetNumberField(TEXT("body"), R.ActiveBodyIndex);
        Obj->SetBoolField(TEXT("passed"), R.bSurveyPassed);
        if (R.bSaturnRingDiscovery)
        {
            Obj->SetBoolField(TEXT("ring_discovery"), true);
        }
        if (R.bHasTourPose)
        {
            Obj->SetNumberField(TEXT("ship_x"), R.TourShipLocation.X);
            Obj->SetNumberField(TEXT("ship_y"), R.TourShipLocation.Y);
            Obj->SetNumberField(TEXT("ship_z"), R.TourShipLocation.Z);
            Obj->SetNumberField(TEXT("ship_yaw"), R.TourShipYaw);
        }
        PhotosArray.Add(MakeShared<FJsonValueObject>(Obj));
    }
    Root->SetArrayField(TEXT("photos"), PhotosArray);

    FString Output;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Output);
    IFileManager& Files = IFileManager::Get();
    const FString Path = GetArchiveFilePath();
    const FString Staged = Path + TEXT(".tmp");
    const FString Backup = Path + TEXT(".bak");
    // 写满或关文件失败时保留上一版星碑。换名期间进程中断可从备份恢复。
    if (!FJsonSerializer::Serialize(Root, Writer) || !Files.MakeDirectory(*FPaths::GetPath(Path), true)
        || !FFileHelper::SaveStringToFile(Output, *Staged, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
    {
        UE_LOG(LogTemp, Warning, TEXT("无法写入星碑临时存档"));
        return false;
    }
    if (Files.FileExists(*Path) && !Files.Move(*Backup, *Path, true, false, false, true))
    {
        UE_LOG(LogTemp, Warning, TEXT("无法备份星碑存档"));
        return false;
    }
    if (!Files.Move(*Path, *Staged, false, false, false, true))
    {
        UE_LOG(LogTemp, Warning, TEXT("无法更新星碑存档，保留上一版"));
        if (Files.FileExists(*Backup))
        {
            Files.Move(*Path, *Backup, false, false, false, true);
        }
        return false;
    }
    return true;
}

void UArkSurveySubsystem::LoadArchiveFromDisk()
{
    TSharedPtr<FJsonObject> Root;
    const auto ReadArchive = [&Root](const FString& Path)
    {
        FString Input;
        return FFileHelper::LoadFileToString(Input, *Path)
            && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Input), Root) && Root.IsValid();
    };
    const FString Path = GetArchiveFilePath();
    const FString Legacy = ArkSavePaths::Previous();
    const auto ReadPair = [&ReadArchive](const FString& File)
    {
        return ReadArchive(File) || ReadArchive(File + TEXT(".bak"));
    };
    if (!ReadPair(Path))
    {
        // 仅在新目录尚无进度时回读旧存档，避免旧数据替换已经建立的新进度。
        if (Legacy.IsEmpty() || IFileManager::Get().FileExists(*Path)
            || IFileManager::Get().FileExists(*(Path + TEXT(".bak")))
            || !ReadPair(Legacy / TEXT("StarStele/Archive.json"))) return;
        UE_LOG(LogTemp,Display,TEXT("已读取旧版安卓星碑，后续进度写入应用专属目录"));
    }

    Root->TryGetNumberField(TEXT("last_sequence"), LastSequence);
    double SavedResPreset = 0.0;
    Root->TryGetBoolField(TEXT("saturn_ring_discovered"), bSaturnRingDiscovered);
    if (Root->TryGetNumberField(TEXT("resolution_preset"), SavedResPreset))
    {
        ResolutionPreset = static_cast<EArkResolutionPreset>(FMath::Clamp(static_cast<int32>(SavedResPreset), 0, 3));
    }
    else
    {
        ResolutionPreset = EArkResolutionPreset::Native100;
    }

    CompletedSectors.Empty();
    const TArray<TSharedPtr<FJsonValue>>* CompletedArray = nullptr;
    if (Root->TryGetArrayField(TEXT("completed"), CompletedArray))
    {
        for (const TSharedPtr<FJsonValue>& Val : *CompletedArray)
        {
            CompletedSectors.Add(static_cast<EArkSectorKind>(static_cast<int32>(Val->AsNumber())));
        }
    }

    PhotographedSolarBodies.Empty();
    const TArray<TSharedPtr<FJsonValue>>* SolarArray = nullptr;
    if (Root->TryGetArrayField(TEXT("solar_visited"), SolarArray))
    {
        for (const TSharedPtr<FJsonValue>& Val : *SolarArray)
        {
            const int32 BIdx = FMath::Clamp(static_cast<int32>(Val->AsNumber()), 0, 15);
            PhotographedSolarBodies.Add(static_cast<EArkSolarBody>(BIdx));
        }
    }

    if (CompletedSectors.Contains(EArkSectorKind::LunarRidge_E06))
    {
        PhotographedSolarBodies.Add(EArkSolarBody::S05_Moon);
    }
    if (CompletedSectors.Contains(EArkSectorKind::SaturnIce_K09) || bSaturnRingDiscovered)
    {
        PhotographedSolarBodies.Add(EArkSolarBody::S10_Saturn);
    }

    PhotographedGalacticBodies.Empty();
    const TArray<TSharedPtr<FJsonValue>>* GalacticArray = nullptr;
    if (Root->TryGetArrayField(TEXT("galactic_visited"), GalacticArray))
    {
        for (const TSharedPtr<FJsonValue>& Val : *GalacticArray)
        {
            const int32 GIdx = FMath::Clamp(static_cast<int32>(Val->AsNumber()), 0, 11);
            PhotographedGalacticBodies.Add(static_cast<EArkGalacticBody>(GIdx));
        }
    }
    bG02BaselineCompleted = false;
    Root->TryGetBoolField(TEXT("g02_completed"), bG02BaselineCompleted);

    PhotographedExtragalacticBodies.Empty();
    const TArray<TSharedPtr<FJsonValue>>* ExtraArray = nullptr;
    if (Root->TryGetArrayField(TEXT("extragalactic_visited"), ExtraArray))
    {
        for (const TSharedPtr<FJsonValue>& Val : *ExtraArray)
        {
            const int32 XIdx = FMath::Clamp(static_cast<int32>(Val->AsNumber()), 0, 7);
            PhotographedExtragalacticBodies.Add(static_cast<EArkExtragalacticBody>(XIdx));
        }
    }

    PhotoArchive.Empty();
    const TArray<TSharedPtr<FJsonValue>>* PhotosArray = nullptr;
    if (Root->TryGetArrayField(TEXT("photos"), PhotosArray))
    {
        for (const TSharedPtr<FJsonValue>& Val : *PhotosArray)
        {
            const TSharedPtr<FJsonObject> Obj = Val->AsObject();
            if (!Obj.IsValid()) continue;
            FArkPhotoReplayRecord R;
            if (Obj->TryGetStringField(TEXT("photo_id"), R.PhotoId))
            {
                FGuid Id;
                if (!FGuid::ParseExact(R.PhotoId, EGuidFormats::Digits, Id)
                    || !Obj->TryGetNumberField(TEXT("sequence"), R.Sequence) || R.Sequence <= 0
                    || !Obj->TryGetStringField(TEXT("image"), R.ImageName) || R.ImageName != PhotoName(R))
                {
                    continue;
                }
                LastSequence = FMath::Max(LastSequence, R.Sequence);
                // 若恰在星碑提交和发布图片之间退出，恢复同一编号的临时图。
                if (!IFileManager::Get().FileExists(*PhotoPath(R, false))
                    && !(HasCompletePng(PhotoPath(R, true)) && RenamePhoto(R))
                    && (Legacy.IsEmpty() || !IFileManager::Get().FileExists(*(Legacy / TEXT("Screenshots") / R.ImageName))))
                {
                    continue;
                }
            }
            Obj->TryGetStringField(TEXT("map"), R.SectorMapPath);
            Obj->TryGetStringField(TEXT("label"), R.SectorLabel);
            Obj->TryGetStringField(TEXT("time"), R.TimestampText);
            Obj->TryGetStringField(TEXT("summary"), R.SummaryText);
            R.CameraMode = static_cast<EArkCameraMode>(static_cast<int32>(Obj->GetNumberField(TEXT("mode"))));
            R.CameraLocation = FVector(Obj->GetNumberField(TEXT("lx")), Obj->GetNumberField(TEXT("ly")), Obj->GetNumberField(TEXT("lz")));
            R.CameraRotation = FRotator(Obj->GetNumberField(TEXT("rp")), Obj->GetNumberField(TEXT("ry")), Obj->GetNumberField(TEXT("rr")));
            R.OrbitFocus = FVector(Obj->GetNumberField(TEXT("fx")), Obj->GetNumberField(TEXT("fy")), Obj->GetNumberField(TEXT("fz")));
            R.OrbitDistance = static_cast<float>(Obj->GetNumberField(TEXT("dist")));
            R.OrbitYaw = static_cast<float>(Obj->GetNumberField(TEXT("oyaw")));
            R.OrbitPitch = static_cast<float>(Obj->GetNumberField(TEXT("opitch")));
            R.FocalLengthMm = static_cast<float>(Obj->GetNumberField(TEXT("focal")));
            R.FOVDeg = static_cast<float>(Obj->GetNumberField(TEXT("fov")));
            R.Waveband = static_cast<EArkWaveband>(static_cast<int32>(Obj->GetNumberField(TEXT("band"))));
            R.ExposureEV = static_cast<float>(Obj->GetNumberField(TEXT("ev")));
            R.StarfieldBrightness = static_cast<float>(Obj->GetNumberField(TEXT("sky")));
            double HabVal = 18.0;
            R.HabitatLightIntensity = Obj->TryGetNumberField(TEXT("hab"), HabVal) ? static_cast<float>(HabVal) : 18.0f;
            double BodyVal = -1.0;
            R.ActiveBodyIndex = Obj->TryGetNumberField(TEXT("body"), BodyVal) ? static_cast<int32>(BodyVal) : -1;
            R.bSurveyPassed = Obj->GetBoolField(TEXT("passed"));
            Obj->TryGetBoolField(TEXT("ring_discovery"), R.bSaturnRingDiscovery);
            R.bHasTourPose = Obj->TryGetNumberField(TEXT("ship_x"), R.TourShipLocation.X)
                && Obj->TryGetNumberField(TEXT("ship_y"), R.TourShipLocation.Y)
                && Obj->TryGetNumberField(TEXT("ship_z"), R.TourShipLocation.Z)
                && Obj->TryGetNumberField(TEXT("ship_yaw"), R.TourShipYaw);
            PhotoArchive.Add(R);
            if (PhotoArchive.Num() >= ReplayLimit)
            {
                break;
            }
        }
    }
    UE_LOG(LogTemp,Display,TEXT("星碑恢复完成，末次序号 %d，回放 %d 条"),LastSequence,PhotoArchive.Num());
}

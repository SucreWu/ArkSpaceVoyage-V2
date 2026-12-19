#include "CoreMinimal.h"

#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
#include "Dom/JsonObject.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Layout/Children.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/SWindow.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
    // 只在显式开启的离屏测试里读取实际绘制出的控件，避免复制布局公式后自证结果。
    struct FArkHudSurvey
    {
        TArray<TSharedPtr<FJsonValue>> Records;
        TSharedPtr<SButton> Target;
        FString Requested;
        FVector2D Origin = FVector2D::ZeroVector;

        void Collect(const TSharedRef<SWidget>& Widget, bool bInHud = false, TSharedPtr<SButton> Button = nullptr)
        {
            if (!Widget->GetVisibility().IsVisible()) return;
            const FString Type = Widget->GetTypeAsString();
            if (Type == TEXT("SArkVoyageHUDWidget"))
            {
                Origin = Widget->GetPaintSpaceGeometry().GetAbsolutePosition();
                bInHud = true;
            }
            if (bInHud && Type == TEXT("SButton")) Button = StaticCastSharedRef<SButton>(Widget);
            if (bInHud && Type == TEXT("STextBlock"))
            {
                const FString Text = StaticCastSharedRef<STextBlock>(Widget)->GetText().ToString();
                const FGeometry& Bounds = Button ? Button->GetPaintSpaceGeometry() : Widget->GetPaintSpaceGeometry();
                const FVector2D Pos = FVector2D(Bounds.GetAbsolutePosition()) - Origin;
                const FVector2D Size = Bounds.GetAbsoluteSize();
                if (Text.IsEmpty() || Size.X <= 0 || Size.Y <= 0) return;
                auto Item = MakeShared<FJsonObject>();
                Item->SetStringField(TEXT("文字"), Text);
                Item->SetBoolField(TEXT("按钮"), Button.IsValid());
                Item->SetNumberField(TEXT("左"), Pos.X);
                Item->SetNumberField(TEXT("顶"), Pos.Y);
                Item->SetNumberField(TEXT("宽"), Size.X);
                Item->SetNumberField(TEXT("高"), Size.Y);
                Records.Add(MakeShared<FJsonValueObject>(Item));
                if (Button && Text == Requested && Button->IsEnabled()) Target = Button;
                return;
            }
            FChildren* Children = Widget->GetChildren();
            if (!Children) return;
            for (int32 Index = 0; Index < Children->Num(); ++Index)
            {
                Collect(Children->GetChildAt(Index), bInHud, Button);
            }
        }
    };

    void SurveyHud(const TArray<FString>& Args, UWorld* World)
    {
        if (!World || !World->IsGameWorld() || !FParse::Param(FCommandLine::Get(), TEXT("ArkHudTest"))) return;
        auto* Viewport = World->GetGameViewport();
        auto Window = Viewport ? Viewport->GetWindow() : nullptr;
        if (!Window) return;
        FArkHudSurvey Survey;
        Survey.Requested = FString::Join(Args, TEXT(" "));
        Survey.Collect(Window.ToSharedRef());
        auto Document = MakeShared<FJsonObject>();
        Document->SetArrayField(TEXT("控件"), Survey.Records);
        Document->SetBoolField(TEXT("已命中"), Survey.Target.IsValid());
        FString Json;
        FJsonSerializer::Serialize(Document, TJsonWriterFactory<>::Create(&Json));
        FFileHelper::SaveStringToFile(Json, *(FPaths::ProjectSavedDir() / TEXT("ArkHudProbe.json")),
                                      FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        if (Survey.Target) Survey.Target->SimulateClick();
    }

    FAutoConsoleCommandWithWorldAndArgs HudProbeCommand(
        TEXT("ark.HudProbe"), TEXT("获取 HUD 可见区域，传入按钮文字时触发该控件"),
        FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&SurveyHud));
}
#endif

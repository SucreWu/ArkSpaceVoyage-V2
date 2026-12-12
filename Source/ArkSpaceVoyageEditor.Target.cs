using UnrealBuildTool;

public class ArkSpaceVoyageEditorTarget : TargetRules
{
    public ArkSpaceVoyageEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
        ExtraModuleNames.Add("ArkSpaceVoyage");
    }
}

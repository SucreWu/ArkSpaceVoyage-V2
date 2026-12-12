using UnrealBuildTool;

public class ArkSpaceVoyageTarget : TargetRules
{
    public ArkSpaceVoyageTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
        ExtraModuleNames.Add("ArkSpaceVoyage");
    }
}

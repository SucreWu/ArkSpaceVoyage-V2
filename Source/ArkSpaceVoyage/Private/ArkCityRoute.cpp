#include "ArkCityRoute.h"
#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#endif

namespace ArkCityRoute
{
    namespace
    {
        // 观景台是带折角的多边形。所有外缘都扣除半径，护栏与梯井侧墙另留构件厚度。
        bool OnLookout(const FVector2D& P)
        {
            static const FVector2D Outline[] = {
                {-32.,9.60}, {-32.,1.22}, {-18.,1.22}, {-18.,6.84},
                {-25.26,4.445}, {-26.45,5.65}, {-28.80,9.60}
            };
            if (P.X < -31.04) return false;
            bool bInside = false;
            for (int32 I=0; I<UE_ARRAY_COUNT(Outline); ++I)
            {
                const FVector2D A = Outline[I];
                const FVector2D B = Outline[(I+1)%UE_ARRAY_COUNT(Outline)];
                const FVector2D Edge = B-A;
                const double T = FMath::Clamp(((P-A)|Edge)/Edge.SizeSquared(),0.,1.);
                if ((P-A-T*Edge).SizeSquared() < FMath::Square(Radius+0.085)) return false;
                if ((A.Y>P.Y) != (B.Y>P.Y) && P.X < A.X+Edge.X*(P.Y-A.Y)/Edge.Y) bInside = !bInside;
            }
            return bInside;
        }
    }

    bool CanStand(const FVector& Feet, bool bUpper, bool bDoorClear)
    {
        if (Feet.ContainsNaN() || !FMath::IsNearlyEqual(Feet.Z,bUpper ? UpperZ : 0.,0.003)) return false;
        const FVector2D P = Plan(Feet);
        const auto In = [&P](double X1, double Y1, double X2, double Y2)
        {
            return P.X>=X1 && P.X<=X2 && P.Y>=Y1 && P.Y<=Y2;
        };

        // 两层唯有停靠的轿厢可走。门扇开启后沿 Y 退到套口，升降期间由控制器锁定步行。
        if (In(-35.42,4.55,-32.42,7.45) || In(-33.,4.94,-30.57,7.06)) return true;
        if (bUpper) return OnLookout(P);
        // 梯厅立柱与门后内框都凸出墙体。内侧按构件前缘留身位，过门段与两边保持重叠。
        if (In(-30.73,2.90,-21.,9.10)) return true;
        if (bDoorClear && (In(-25.44,17.91,-23.16,21.47) || In(-23.55,19.14,-21.22,20.86))) return true;
        if (P.X>19.45)
        {
            return P.X<=25.34 && (FMath::Abs(P.Y-SuitY)<=1.12 || FMath::Abs(P.Y-D08Y)<=1.12);
        }

        if (!In(-21.45,1.8,19.45,35.75)) return false;
        if (In(-19.05-Radius,12.96-Radius,-13.92+Radius,19.04+Radius)) return false;
        if ((P-FVector2D(12.,25.)).SizeSquared()<FMath::Square(3.+Radius)) return false;
        return (P-FVector2D(-13.48,16.306)).SizeSquared()>=FMath::Square(0.60);
    }

    bool NeedsDoor(const FVector& Feet)
    {
        const FVector2D P = Plan(Feet);
        return (P.X < -21.38 && P.Y>17.5 && P.Y<22.) || (P.X < -19.1 && FMath::Abs(P.Y-20.)<1.84);
    }

    bool IsInside(const FVector& Feet)
    {
        const FVector2D P = Plan(Feet);
        return P.X < -22.64 && P.Y>17.50 && P.Y<22.;
    }

    EPort Port(const FVector& Feet, bool bUpper)
    {
        const FVector2D P = Plan(Feet);
        if (P.X<=-32.65 && P.X>=-35.42 && FMath::Abs(P.Y-6.)<=1.45) return EPort::Lift;
        if (!bUpper && P.X>=19.05 && P.X<=25.34)
        {
            if (FMath::Abs(P.Y-SuitY)<=1.12) return EPort::Suit;
            if (FMath::Abs(P.Y-D08Y)<=1.12) return EPort::Annex;
        }
        return EPort::None;
    }

    EPort Interaction(const FVector& Feet, bool bUpper, const FRotator& Look)
    {
        const EPort Place = Port(Feet, bUpper);
        if (Place == EPort::Suit || Place == EPort::Annex)
        {
            // 机甲实验室和生态区的梯厢均沿世界正 Y 轴向内。仅核对水平视线，允许抬头看门牌。
            constexpr double HalfAngle = 55.;
            if (FMath::Abs(FMath::FindDeltaAngleDegrees(Look.Yaw, 90.)) > HalfAngle) return EPort::Lobby;
        }
        return Place;
    }

    FVector Landing(bool bAnnex, FRotator& Look)
    {
        Look=FRotator(2.,-90.,0.);
        return Deck(20.,bAnnex ? D08Y : SuitY);
    }
}

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FArkCityHomeTest, "Ark.Interior.CityHome",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FArkCityHomeTest::RunTest(const FString& Parameters)
{
    using namespace ArkCityRoute;
    for (const bool bAnnex : {true, false})
    {
        FRotator ReturnLook;
        const FVector Exit = Landing(bAnnex, ReturnLook);
        const double Along = bAnnex ? D08Y : SuitY;
        const EPort Destination = bAnnex ? EPort::Annex : EPort::Suit;
        TestTrue(TEXT("从功能区返回原梯口"), Exit.Equals(Deck(20., Along)) && CanStand(Exit,false,false));
        TestTrue(TEXT("回程面向广场，禁止连续换乘"), Interaction(Exit,false,ReturnLook) == EPort::Lobby);
        TestTrue(TEXT("直行可走出客梯"), CanStand(Exit+ReturnLook.Vector().GetSafeNormal2D(),false,false));
        for (const double Yaw : {35.,90.,145.,-270.})
        {
            TestTrue(TEXT("面向内侧可乘正确客梯"), Interaction(Exit,false,FRotator(65.,Yaw,0.)) == Destination);
        }
        for (const double Yaw : {0.,34.,146.,180.,-90.})
        {
            TestTrue(TEXT("侧身与贴墙不触发换乘"),
                Interaction(Deck(23.5,Along+1.08),false,FRotator(0.,Yaw,0.)) == EPort::Lobby);
        }
        TestTrue(TEXT("门外不触发"), Port(Deck(18.8,Along),false) == EPort::None);
        TestTrue(TEXT("高台与甲板隔离"), Port(Exit,true) == EPort::None);
        TestFalse(TEXT("不能穿过梯侧壁"), CanStand(Deck(23.5,Along+1.14),false,false));
    }
    const FVector Home = Deck(-24.,20.);
    TestTrue(TEXT("个人舱只在开门后能进入"), IsInside(Home) && !CanStand(Home,false,false) && CanStand(Home,false,true));
    TestTrue(TEXT("观景梯仍独立可用"), Interaction(Deck(-34.,6.),false,FRotator::ZeroRotator) == EPort::Lift);
    return !HasAnyErrors();
}
#endif

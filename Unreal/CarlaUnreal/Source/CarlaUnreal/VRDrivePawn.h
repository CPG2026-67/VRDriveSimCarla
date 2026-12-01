// VRDrivePawn.h
#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "VRDrivePawn.generated.h"

class UCameraComponent;
class USceneComponent;
class UInputMappingContext;
class UInputAction;
class ACarlaWheeledVehicle;
class AWheeledVehicleAIController;
class APlayerController;
struct FInputActionValue;

UCLASS()
class CARLAUNREAL_API AVRDrivePawn : public APawn
{
    GENERATED_BODY()

public:
    AVRDrivePawn();
    virtual void Tick(float DeltaSeconds) override;
    virtual void SetupPlayerInputComponent(
        class UInputComponent* PlayerInputComponent
    ) override;
    virtual void OnConstruction(const FTransform& Transform) override;

protected:
    virtual void BeginPlay() override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
    USceneComponent* Root;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
    USceneComponent* VROrigin;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "VR")
    UCameraComponent* VRCamera;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
    UInputMappingContext* DrivingContext = nullptr;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
    UInputAction* IA_Throttle = nullptr;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
    UInputAction* IA_Steer = nullptr;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
    UInputAction* IA_Brake = nullptr;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
    UInputAction* IA_Handbrake = nullptr;

    // CARLA copies actor attributes to Unreal tags as "key:value" on registration.
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vehicle")
    FName VehicleTag = TEXT("role_name:hero");

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Vehicle")
    FVector SeatOffset = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "VR")
    bool bAutoRecenterHMDOnWear = true;

private:
    UPROPERTY()
    ACarlaWheeledVehicle* TargetVehicle = nullptr;

    UPROPERTY()
    AWheeledVehicleAIController* VehicleAI = nullptr;

    bool bDidRecenterAfterTracking = false;

    float ThrottleValue = 0.f;
    float SteerValue = 0.f;
    float BrakeValue = 0.f;
    bool bHandbrake = false;

    void ResolveTargetVehicle();
    void SetupTargetVehicle();
    void SetupVehicleAIController();
    void ApplyVehicleInput();

    void OnThrottle(const FInputActionValue& Value);
    void OnSteer(const FInputActionValue& Value);
    void OnBrake(const FInputActionValue& Value);
    void OnHandbrakePressed(const FInputActionValue& Value);
    void OnHandbrakeReleased(const FInputActionValue& Value);
};
// VRDrivePawn.cpp

#include "VRDrivePawn.h"

#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Engine/LocalPlayer.h"
#include "Kismet/GameplayStatics.h"
#include "HeadMountedDisplayFunctionLibrary.h"
#include "Vehicle/CarlaWheeledVehicle.h"
#include "Vehicle/VehicleControl.h"
#include "Vehicle/VehicleInputPriority.h"
#include "Vehicle/VehiclePhysicsControl.h"
#include "Vehicle/WheeledVehicleAIController.h"

DEFINE_LOG_CATEGORY_STATIC(LogVRDrive, Log, All);

AVRDrivePawn::AVRDrivePawn()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PostPhysics;

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    VROrigin = CreateDefaultSubobject<USceneComponent>(TEXT("VROrigin"));
    VROrigin->SetupAttachment(Root);

    VRCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("VRCamera"));
    VRCamera->SetupAttachment(VROrigin);
    VRCamera->bLockToHmd = true;

    AutoPossessPlayer = EAutoReceiveInput::Player0;
    SetActorEnableCollision(false);
}

void AVRDrivePawn::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
}

void AVRDrivePawn::BeginPlay()
{
    Super::BeginPlay();

    UE_LOG(LogVRDrive, Warning, TEXT("===== VRDrivePawn BeginPlay ====="));

    // --- 1. Find or spawn vehicle ---
    ResolveTargetVehicle();

    if (!TargetVehicle && VehicleBlueprintClass)
    {
        FActorSpawnParameters SpawnParams;
        SpawnParams.SpawnCollisionHandlingOverride =
            ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

        AActor* SpawnedActor = GetWorld()->SpawnActor<AActor>(
            VehicleBlueprintClass, GetActorLocation(), GetActorRotation(), SpawnParams);

        if (SpawnedActor)
        {
            TargetVehicle = Cast<ACarlaWheeledVehicle>(SpawnedActor);
            if (TargetVehicle)
            {
                UE_LOG(LogVRDrive, Warning, TEXT("[OK] Spawned vehicle: %s"), *TargetVehicle->GetName());
            }
            else
            {
                UE_LOG(LogVRDrive, Error, TEXT("[FAIL] Spawned actor not ACarlaWheeledVehicle: %s"),
                    *SpawnedActor->GetClass()->GetName());
            }
        }
    }

    if (!TargetVehicle)
    {
        UE_LOG(LogVRDrive, Error, TEXT("[FAIL] No vehicle found or spawned!"));
        return;
    }

    UE_LOG(LogVRDrive, Warning, TEXT("[OK] TargetVehicle: %s (Class: %s)"),
        *TargetVehicle->GetName(), *TargetVehicle->GetClass()->GetName());

    // --- 2. Ensure AI controller (DReyeVR approach) ---
    SetupVehicleAIController();

    // --- 3. Enable sweep wheel collision (matches Python script) ---
    FVehiclePhysicsControl PhysicsControl = TargetVehicle->GetVehiclePhysicsControl();
    PhysicsControl.UseSweepWheelCollision = true;
    TargetVehicle->ApplyVehiclePhysicsControl(PhysicsControl);
    UE_LOG(LogVRDrive, Warning, TEXT("[OK] UseSweepWheelCollision enabled"));

    // --- 4. Diagnostics ---
    if (USkeletalMeshComponent* Mesh = TargetVehicle->GetMesh())
    {
        UE_LOG(LogVRDrive, Warning, TEXT("[DIAG] SimulatePhysics=%d CollisionEnabled=%d"),
            Mesh->IsSimulatingPhysics(), (int32)Mesh->GetCollisionEnabled());
    }
    if (auto* MC = TargetVehicle->GetVehicleMovementComponent())
    {
        UE_LOG(LogVRDrive, Warning, TEXT("[DIAG] MoveComp Active=%d TickEnabled=%d"),
            MC->IsActive(), MC->IsComponentTickEnabled());
    }

    // --- 5. Setup player input ---
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC)
    {
        UE_LOG(LogVRDrive, Error, TEXT("[FAIL] No PlayerController!"));
        return;
    }

    if (ULocalPlayer* LP = PC->GetLocalPlayer())
    {
        if (UEnhancedInputLocalPlayerSubsystem* Subsys =
            ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(LP))
        {
            if (DrivingContext)
            {
                Subsys->ClearAllMappings();
                Subsys->AddMappingContext(DrivingContext, 0);
                UE_LOG(LogVRDrive, Warning, TEXT("[OK] DrivingContext: %s"), *DrivingContext->GetName());
            }
        }
    }

    UE_LOG(LogVRDrive, Warning, TEXT("  IA_Throttle:  %s"), IA_Throttle ? *IA_Throttle->GetName() : TEXT("NULL"));
    UE_LOG(LogVRDrive, Warning, TEXT("  IA_Steer:     %s"), IA_Steer ? *IA_Steer->GetName() : TEXT("NULL"));
    UE_LOG(LogVRDrive, Warning, TEXT("  IA_Brake:     %s"), IA_Brake ? *IA_Brake->GetName() : TEXT("NULL"));
    UE_LOG(LogVRDrive, Warning, TEXT("  IA_Handbrake: %s"), IA_Handbrake ? *IA_Handbrake->GetName() : TEXT("NULL"));
    UE_LOG(LogVRDrive, Warning, TEXT("===== VRDrivePawn BeginPlay Complete ====="));
}

void AVRDrivePawn::SetupVehicleAIController()
{
    // DReyeVR's key insight: the vehicle MUST be possessed by AWheeledVehicleAIController.
    // Its Tick() calls FlushVehicleControl() which is the ONLY thing that sends
    // buffered inputs to BaseMovementComponent->ProcessControl() -> physics engine.

    AController* Existing = TargetVehicle->GetController();

    if (Existing)
    {
        VehicleAI = Cast<AWheeledVehicleAIController>(Existing);
        if (VehicleAI)
        {
            UE_LOG(LogVRDrive, Warning, TEXT("[OK] Vehicle already has WheeledVehicleAIController"));
            return;
        }
        else
        {
            UE_LOG(LogVRDrive, Warning, TEXT("[WARN] Vehicle has wrong controller: %s — replacing"),
                *Existing->GetClass()->GetName());
            Existing->UnPossess();
            Existing->Destroy();
        }
    }

    // Spawn the correct AI controller explicitly
    FActorSpawnParameters SpawnParams;
    SpawnParams.SpawnCollisionHandlingOverride =
        ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    VehicleAI = GetWorld()->SpawnActor<AWheeledVehicleAIController>(
        AWheeledVehicleAIController::StaticClass(),
        TargetVehicle->GetActorLocation(),
        TargetVehicle->GetActorRotation(),
        SpawnParams
    );

    if (VehicleAI)
    {
        VehicleAI->Possess(TargetVehicle);
        UE_LOG(LogVRDrive, Warning, TEXT("[OK] Spawned & possessed WheeledVehicleAIController"));

        // Verify possession worked
        AController* Check = TargetVehicle->GetController();
        if (Check == VehicleAI)
        {
            UE_LOG(LogVRDrive, Warning, TEXT("[OK] Vehicle is now possessed by AI controller"));
        }
        else
        {
            UE_LOG(LogVRDrive, Error, TEXT("[FAIL] Possess() did not stick! Controller is: %s"),
                Check ? *Check->GetClass()->GetName() : TEXT("NULL"));
        }
    }
    else
    {
        UE_LOG(LogVRDrive, Error, TEXT("[FAIL] Could not spawn WheeledVehicleAIController!"));
    }
}

void AVRDrivePawn::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (!TargetVehicle)
    {
        ResolveTargetVehicle();
        return;
    }

    // Auto recenter HMD
    if (bAutoRecenterHMDOnWear && !bDidRecenterAfterTracking)
    {
        if (UHeadMountedDisplayFunctionLibrary::IsHeadMountedDisplayEnabled() &&
            UHeadMountedDisplayFunctionLibrary::HasValidTrackingPosition())
        {
            UHeadMountedDisplayFunctionLibrary::ResetOrientationAndPosition();
            bDidRecenterAfterTracking = true;
        }
    }

    // Lock pawn to vehicle
    FVector TargetLocation = TargetVehicle->GetActorLocation() +
        TargetVehicle->GetActorRotation().RotateVector(SeatOffset);
    SetActorLocation(TargetLocation, false, nullptr, ETeleportType::TeleportPhysics);
    SetActorRotation(FRotator(0.f, TargetVehicle->GetActorRotation().Yaw, 0.f),
        ETeleportType::TeleportPhysics);

    // Apply inputs
    ApplyVehicleInput();
}

void AVRDrivePawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);

    UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(PlayerInputComponent);
    if (!EIC) return;

    if (IA_Throttle)
    {
        EIC->BindAction(IA_Throttle, ETriggerEvent::Triggered, this, &AVRDrivePawn::OnThrottle);
        EIC->BindAction(IA_Throttle, ETriggerEvent::Completed, this, &AVRDrivePawn::OnThrottle);
    }
    if (IA_Steer)
    {
        EIC->BindAction(IA_Steer, ETriggerEvent::Triggered, this, &AVRDrivePawn::OnSteer);
        EIC->BindAction(IA_Steer, ETriggerEvent::Completed, this, &AVRDrivePawn::OnSteer);
    }
    if (IA_Brake)
    {
        EIC->BindAction(IA_Brake, ETriggerEvent::Triggered, this, &AVRDrivePawn::OnBrake);
        EIC->BindAction(IA_Brake, ETriggerEvent::Completed, this, &AVRDrivePawn::OnBrake);
    }
    if (IA_Handbrake)
    {
        EIC->BindAction(IA_Handbrake, ETriggerEvent::Started, this, &AVRDrivePawn::OnHandbrakePressed);
        EIC->BindAction(IA_Handbrake, ETriggerEvent::Completed, this, &AVRDrivePawn::OnHandbrakeReleased);
    }
}

void AVRDrivePawn::ResolveTargetVehicle()
{
    // Search by tag
    TArray<AActor*> Tagged;
    UGameplayStatics::GetAllActorsWithTag(GetWorld(), VehicleTag, Tagged);
    for (AActor* Actor : Tagged)
    {
        TargetVehicle = Cast<ACarlaWheeledVehicle>(Actor);
        if (TargetVehicle) return;
    }

    // Search by class
    TArray<AActor*> AllVehicles;
    UGameplayStatics::GetAllActorsOfClass(GetWorld(), ACarlaWheeledVehicle::StaticClass(), AllVehicles);
    if (AllVehicles.Num() > 0)
    {
        TargetVehicle = Cast<ACarlaWheeledVehicle>(AllVehicles[0]);
    }
}

void AVRDrivePawn::ApplyVehicleInput()
{
    if (!TargetVehicle) return;

    const float FinalThrottle = FMath::Clamp(FMath::Max(0.f, ThrottleValue), 0.f, 1.f);
    const float FinalSteer = FMath::Clamp(SteerValue, -1.f, 1.f);
    const float FinalBrake = FMath::Clamp(BrakeValue + FMath::Max(0.f, -ThrottleValue), 0.f, 1.f);

    // Build FVehicleControl — same struct used by Python API and DReyeVR
    FVehicleControl Control;
    Control.Throttle = FinalThrottle;
    Control.Steer = FinalSteer;
    Control.Brake = FinalBrake;
    Control.bHandBrake = bHandbrake;
    Control.bReverse = false;
    Control.bManualGearShift = false;
    Control.Gear = 0;

    // Step 1: Buffer the control with User priority (overrides AI)
    TargetVehicle->ApplyVehicleControl(Control, EVehicleInputPriority::User);

    // Step 2: Explicitly flush — sends to BaseMovementComponent->ProcessControl()
    // The AI controller should also flush on its tick, but we do it here too
    // to guarantee our inputs reach physics THIS frame
    TargetVehicle->FlushVehicleControl();

    // Log every ~2 seconds
    static int32 FrameCounter = 0;
    if (++FrameCounter % 120 == 0)
    {
        UE_LOG(LogVRDrive, Warning,
            TEXT("[INPUT] T=%.2f S=%.2f B=%.2f HB=%d Speed=%.1f HasAI=%d"),
            FinalThrottle, FinalSteer, FinalBrake, bHandbrake,
            TargetVehicle->GetVehicleForwardSpeed(),
            VehicleAI != nullptr && TargetVehicle->GetController() == VehicleAI);
    }
}

void AVRDrivePawn::OnThrottle(const FInputActionValue& Value)
{
    ThrottleValue = Value.Get<float>();
}

void AVRDrivePawn::OnSteer(const FInputActionValue& Value)
{
    SteerValue = Value.Get<float>();
}

void AVRDrivePawn::OnBrake(const FInputActionValue& Value)
{
    BrakeValue = Value.Get<float>();
}

void AVRDrivePawn::OnHandbrakePressed(const FInputActionValue& Value)
{
    bHandbrake = true;
}

void AVRDrivePawn::OnHandbrakeReleased(const FInputActionValue& Value)
{
    bHandbrake = false;
}
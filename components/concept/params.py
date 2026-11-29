"""
EVERY DIMENSION OF THE TUG CONCEPT LIVES IN THIS FILE.

Units: millimetres, grams, Thai baht. Change a number, then rebuild:
    & "$env:LOCALAPPDATA\\windrider-venv\\Scripts\\python.exe" cad\\build.py "concept"

Where each number came from is marked at the end of its line:
    [C] caliper      owner's caliper (windrider-787-build/docs/measurements.md, Freewing AL37)
    [B] Boeing       Boeing's published 757-200 figure at 1:25 (rc-757-build/reference/boeing_757-200.csv)
    [R] reference    measured off the Goldhofer AST-2 photos (references.md), as a share of the
                     overall length L or of the front wheel's diameter D
    [S] shop         the shop library line (Mini RC / ABC Flying)
    [M] maker        the maker's or a retailer's listing
    [P] estimate     Claude's estimate: a starting value only, to be measured or confirmed
    [D] design       a choice made for this concept

Axes (tug frame, like the aircraft projects): X aft, from the bumper towards the open end; Y to the
right; Z up from the ground. Origin: on the ground under the centre of the nose wheel cup, which is
where the aircraft's nose axle sits once it is caught. The right-hand side beam, wheels, gearmotor and
fender are modelled; the left are mirror images. The cab is on the right, as on Swissport's AST-2s.
"""

# ------------------------------------------------------- design case: the aircraft --
# The RC 757 at 1:25 on the Freewing AL37 nose gear (the 787 uses the same gear).
AIRCRAFT_KG = 5.0             # heaviest aircraft to tow                              [owner]
NOSE_LOAD_SHARE = 0.15        # share of the aircraft's weight on its nose gear       [P] (8-15 % usual)
NOSE_WHEEL_D = 43.7           # AL37 wheel diameter                                   [C]
NOSE_WHEELS_ACROSS = 43.5     # both wheels, outside to outside at the axle           [C]
NOSE_WHEEL_W = 14.0           # one wheel's width (leaves room for the 12 mm leg)     [P]
NOSE_LEG_D = 12.0             # leg tube diameter                                     [C]
NOSE_OVERHANG = 5890 / 25     # 757 nose tip ahead of the nose axle (5.89 m)          [B]
FUS_W = 3760 / 25             # 757 fuselage width (3.76 m)                           [B]
FUS_H = 4010 / 25             # 757 fuselage height (4.01 m)                          [B]
BELLY_Z = 95.0                # belly height beside the nose gear, gear down          [P] to measure
NOSE_TIP_Z = 150.0            # nose tip height above the ground                      [P] to measure
NOSE_TAPER = 300.0            # nose tip to where the fuselage reaches full size      [P]

# ------------------------------------------- the look: Goldhofer AST-2, older generation --
# Proportions off the side view "Goldhofer pushback tractor at Zurich International Airport (2012)":
# length 7.8 D; front axle 0.31 L, nose wheel 0.74 L, rear axle 0.84 L; cab 0.02-0.27 L, roof 1.9 D;
# box from 0.155 L, box and deck 1.2 D; ramps 0.36-0.54 L down to beams of 0.76 D; rear section 1.0 D.
WHEEL_D = 63.5                # Mini RC rubber PU wheel 2.5" (plastic hub, 4 mm hole) [S]  = D
WHEEL_W = 24.0                # its width                                             [S]
LENGTH = 495.0                # 7.8 D, bumper to lamp boxes                           [R]
X_FRONT = -375.0              # bumper face: puts the cup at 0.76 L, clear of the nose [D]
X_REAR = X_FRONT + LENGTH     # rear face of the lamp boxes
HALF_W = 110.0                # half the overall width                                [D]
OPEN_HALF_W = 50.0            # half the opening between the beams                    [D]
Z_BOTTOM = 12.0               # ground clearance under the body                       [D]
SKIN = 0.8                    # body walls and deck: two lines, tougher               [owner, 29 Nov 2026]
CORNER_R = 10.0               # plan-view corner radius at the front                  [D]

# front section
BUMPER_T = 6.0                # bumper depth; the body starts behind it               [D]
X_BODY = X_FRONT + BUMPER_T
Z_LOW = 38.0                  # cab floor and the lower body at the front: 0.6 D       [R]
Z_STEP = 24.0                 # step plate at the left front                          [R]
Z_DECK = 77.0                 # box and deck: 1.2 D                                   [R]
X_BOX = -298.0                # box front, 0.155 L; the step plate is ahead of it    [R]
X_RAMP = -197.0               # deck ends and the ramp starts: 0.36 L                [R]
X_SPLIT = -108.0              # ramp ends, beams and opening start: 0.54 L            [R]
Z_BEAM = 48.0                 # beams: 0.76 D                                         [R]
Z_FLOOR = 38.0                # floor between the two ramps, ahead of the opening      [R]
Z_REAR = 63.5                 # rear section: 1.0 D                                   [R]
X_RISE = (0.0, 15.0)          # where the beams rise to the rear section: 0.76-0.79 L [R]

# wheels
WHEEL_INSET = 2.0             # front wheel's outer face inside the body side         [D]
X_FRONT_AXLE = -215.0         # 0.32 L (photo 0.31 L): the cab ends ahead of the arch [R]
X_REAR_AXLE = 41.0            # 0.84 L                                                [R]
ARCH_R = 44.0                 # front wheel arch, room to steer                       [D]
FRONT_WELL_INNER_Y = 64.0     # inner face of a front wheel well (clears 30 deg lock) [D]
STEER_MAX = 30.0              # degrees each way                                      [D]
REAR_WHEEL_Y0 = 84.0          # rear wheel's inner face; it sits in an arch in the side [R]

# cab (right front corner)
CAB_X = (-365.0, -262.0)      # 0.02-0.23 L (photo to 0.27 L; ends ahead of the arch) [R]
CAB_Y = (-58.0, 108.0)        # 166 wide, about three quarters of the width           [owner, 29 Nov 2026]
CAB_TOP = 121.0               # roof: 1.9 D                                           [R]
CAB_SCREEN = (62.0, 6.0)      # windscreen starts this high and leans back this far   [R]
CAB_WINDOW_Z = (66.0, 115.0)  # window band                                           [R]

# bumper and grille guard
BUMPER_Z = (10.0, 26.0)       # bumper bar                                            [R]
GUARD_TOP = 62.0              # mesh guard in front of the cab's lower half           [R]

# rear: lamp boxes behind the rear wheels, mudguards over them
ENDCAP_X = (80.0, X_REAR)     #                                                       [R]
ENDCAP_Z = (18.0, 75.0)       #                                                       [R]
FENDER_GAP, FENDER_T = 4.0, 2.0  # mudguard: gap over the tyre, thickness             [D]

PERF_D, PERF_PITCH = 2.2, 4.0  # perforated side panels, as on the AST-2              [D]

# ------------------------------------------------- lift arm and wheel cup --
PIVOT_X = -150.0              # lift arm pivot, inside the front section              [D]
PIVOT_Z = 9.0                 #                                                       [D]
ARM_HALF_W = 15.0             # arm half-width                                        [D]
ARM_Z = (2.0, 10.0)           # arm bottom and top, lowered                           [D]
ARM_WALL = 1.2                #                                                       [D]
PLATE_Z = (2.0, 5.0)          # cup floor, lowered: 2 mm off the ground, 3 mm thick   [D]
CUP_R_IN = 33.0               # inside radius of the cup's fence                      [D]
CUP_WALL = 2.4                # fence thickness                                       [D]
FENCE_TOP = 18.0              # fence top (13 mm above the floor)                     [D]
FENCE_END_X = 20.0            # the fence runs back to here; open behind it           [D]
RAMP_X = (36.0, 46.0)         # entry ramp at the back of the floor                   [D]
LIFT = 15.0                   # how far the cup rises at its centre                   [D]

# gate: a bar that swings down behind the wheels about a fore-and-aft pin on the right
GATE_X = 34.0                 # bar centre line                                       [D]
GATE_PIN_Y = 33.0             # the pin is at the right-hand end                      [D]
GATE_Z = (6.0, 14.0)          # bar bottom and top, closed                            [D]
GATE_T = 6.0                  # bar thickness fore and aft                            [D]

# ------------------------------------------------- bought parts, as placed --
GEARBOX = (46.0, 25.0, 32.0)  # JGY-370 gearbox: along X, along the shaft (Y), Z       [M]
MOTOR_D, MOTOR_L = 24.4, 30.8 # its 370-size motor (points aft)                       [M]
GEARMOTOR_RPM = 155.0         # output speed at 12 V, no load (150-160 rpm version)   [D]
GEARMOTOR_STALL = 2.2         # kg·cm at 12 V, the 160 rpm version                    [M]
GEARMOTOR_G = 162.0           # each                                                  [M]
BATTERY = (105.0, 34.0, 26.0, 125.0)    # owner's Helicox 3S 1500: L, W, H, g          [P] to measure
BATTERY_V = 11.1              # 3S                                                    [D]
ESC = (35.5, 32.2, 18.0, 39.0)          # QuicRun WP 1060: L, W, H, g                   [M]
RECEIVER = (36.0, 22.0, 13.0, 10.0)     # RadioLink R6FG: L, W, H, g                    [P]
SERVO_STEER = (28.0, 13.0, 29.7, 17.5)  # JX PDI-1181MG: L, W, H, g                    [S]
SERVO_LIFT = (40.7, 19.7, 42.9, 55.0)   # Tower Pro MG946R                             [S]
SERVO_GATE = (23.2, 12.0, 25.5, 10.0)   # JX PDI-1109MG                                [S]
WHEEL_G = 22.0                # each PU wheel                                         [P]
SMALL_HW_G = 60.0             # screws, axles, pushrods, wires                        [P]
STEEL_DENSITY = 7.85          # g/cm3 (ballast)                                       [P]
BALLAST_X = (-60.0, 15.0)     # steel in each beam, ahead of the gearbox              [D]

# small printed parts not modelled yet: steering forks and tie rod, drive hubs, hub caps,
# servo and battery mounts, internal ribs
SMALL_PRINTED_G = 60.0        # allowance                                             [P]

# ------------------------------------------------------- traction and speed --
GRIP = 0.6                    # PU tyre on dry tarmac or concrete                     [P]
ROLL_TARMAC = 0.04            # rolling resistance, small RC wheels on tarmac         [P]
SLOPE = 0.02                  # 2 % slope                                             [D]
ACCEL = 0.3                   # m/s2 when pulling away                                [D]
LOAD_FACTOR = 0.8             # loaded speed as a share of no-load speed              [P]

BUDGET_THB = 7000             # owner's first target, prints included                 [owner]
BUDGET_NOTE = "owner: get the geometry right first, a higher print cost is fine (29 Nov 2026)"

# -------------------------------------------------------------- printing --
PRINT = dict(
    process="FDM",
    material="ASA",           # Bangkok heat
    layer_height=0.16,        # shop options: 0.08 / 0.16 / 0.24
    infill=10,                # shop options: 10 / 25 / 50 / 80; the shells have nothing to fill
    min_wall=0.75,            # the body is drawn with 0.8 mm walls (two lines)
    notes=["กรุณาวางชิ้นงานตามไฟล์ ไม่ต้องหมุน"],   # lay the part as in the file, don't turn it
)
CRADLE_SPEC = dict(infill=50)  # lift arm, cup and gate carry the nose load            [D]
SOLID_SPEC = dict(infill=80)   # bumper, mudguards, small fittings                     [D]

COLOURS = dict(aircraft=0xD8C8A8, tyre=0x2B2B2B, motor=0x5A6068, battery=0x3E6FB0, esc=0x404040,
               servo=0x1F3A5F, ballast=0x6B6B6B)

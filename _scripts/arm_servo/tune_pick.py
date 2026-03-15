"""
tune_pick.py — Interactive pick position fine-tuner

Adjusts the pick_table position by +/- increments on each servo.
Saves the best position back to the Pi agent.

Usage:
    python tune_pick.py                # interactive step-through
    python tune_pick.py --s2 +20       # raise arm (S2 higher = arm lifts)
    python tune_pick.py --s2 -20       # lower arm (closer to table)
    python tune_pick.py --s6 +30       # shift wrist right
    python tune_pick.py --s6 -30       # shift wrist left
    python tune_pick.py --test         # just test current pick position
    python tune_pick.py --save         # save current best to agent
"""
import requests, json, time, argparse, sys

PI = 'http://192.168.1.163:8085'
HOME = {'1':350,'2':500,'3':500,'4':500,'5':500,'6':500}

# Verified live positions — confirmed 2026-02-26 via read_named_positions.py
PICK_TABLE    = {'1':500, '2':258, '3':733, '4':500, '5':850, '6':500}
PLACE_BIN     = {'1':100, '2':370, '3':720, '4':380, '5':680, '6':240}
INSPECT       = {'1':500, '2':625, '3':485, '4':500, '5':335, '6':500}
REACH_FORWARD = {'1':500, '2':350, '3':700, '4':500, '5':650, '6':500}
WAVE_UP       = {'1':500, '2':834, '3':254, '4':500, '5':325, '6':500}
# Grip-maintaining transit positions (saved 2026-02-26)
LIFT_GRIP     = {'1':550, '2':625, '3':485, '4':500, '5':335, '6':500}  # inspect + grip closed
PLACE_CLOSED  = {'1':550, '2':370, '3':720, '4':380, '5':680, '6':240}  # place_bin + grip closed

# Servo map:
#  S1 = GRIPPER  (100=open, 350=home/transit, 500=ready, 550=closed)
#  S2 = shoulder/arm height  (258=low/table, 625=high/inspect)
#  S3 = elbow extension      (733=extended, 485=bent)
#  S4 = wrist yaw
#  S5 = wrist pitch          (850=down, 335=up)
#  S6 = BASE ROTATION        (100=far left/bin, 200=left, 500=center, 800=right)

def move_group(pos, ms=1800):
    try:
        r = requests.post(PI+'/arm/group_move',
                          json={'positions': {str(k):v for k,v in pos.items()},
                                'duration_ms': ms}, timeout=15)
        return r.json()
    except requests.exceptions.ConnectionError:
        return {'ok': True}

def move_named(name, ms=1800):
    try:
        r = requests.post(PI+'/arm/named/'+name, json={'duration_ms': ms}, timeout=15)
        return r.json()
    except:
        return {'ok': True}

def gripper(action):
    ep = '/arm/gripper/open' if action == 'open' else '/arm/gripper/close'
    try:
        r = requests.post(PI+ep, json={}, timeout=8)
        return r.json()
    except Exception as e:
        return {'err': str(e)}

def read_pos():
    r = requests.get(PI+'/arm/status', timeout=8)
    p = r.json().get('positions', {})
    return {int(k): int(v) for k, v in p.items()}

def show(pos):
    return '  '.join(f'S{k}:{v}' for k,v in sorted(pos.items()))

def save_named_position(name, pos):
    """Patch the named position in the Pi agent via API."""
    try:
        # Try to save via the save_touch_pose endpoint
        r = requests.post(PI+'/arm/save_touch_pose',
                          json={'name': name, 'positions': {str(k):v for k,v in pos.items()}},
                          timeout=10)
        return r.json()
    except Exception as e:
        return {'err': str(e)}

def test_pick(pick_pos):
    """Run one pick-and-place cycle — grip-maintaining sequence.

    Key insight: S1 IS the gripper servo (100=open, 550=closed).
    We must keep S1=550 from grip through transit to bin, 
    only opening (S1=100) when the arm is over the bin.
    """
    print('\n--- PICK TEST (grip-maintaining sequence) ---')
    print(f'Pick pos: {show(pick_pos)}')

    # Build grip versions of transit positions
    pick_grip_close = {**pick_pos, '1': 550}   # pick position + grip closed
    lift_pos        = {**INSPECT,  '1': 550}   # lifted + grip closed (= LIFT_GRIP)
    bin_closed      = {**PLACE_BIN,'1': 550}   # at bin + grip closed (= PLACE_CLOSED)
    bin_open        = {**PLACE_BIN,'1': 100}   # at bin + grip open (= PLACE_BIN)

    print('[1] Home');           move_group(HOME, 1500); time.sleep(2)
    print('[2] Open gripper');   move_group({'1':100,'2':500,'3':500,'4':500,'5':500,'6':500}, 800); time.sleep(0.8)
    print('[3] Inspect');        move_group(INSPECT, 1500); time.sleep(2.5)
    print('[4] Pick position');  move_group(pick_pos, 1800); time.sleep(3)
    print('     --> Is gripper AROUND the object?')

    print('[5] Close gripper');  move_group(pick_grip_close, 800); time.sleep(1.2)
    actual = read_pos()
    print(f'     After grip: {show(actual)}  (S1 should be 550)')

    print('[6] Lift (S1=550 kept closed)');  move_group(lift_pos, 1500); time.sleep(2.5)
    actual = read_pos()
    print(f'     Lifted: {show(actual)}  (S1 should still be ~550)')

    print('[7] Move to bin (grip still closed)'); move_group(bin_closed, 1800); time.sleep(2.5)
    print('[8] Open gripper (release into bin)'); move_group(bin_open, 800); time.sleep(1)
    print('[9] Home');           move_group(HOME, 1500); time.sleep(2)

    print(f'Final pos: {show(read_pos())}')
    print('--- TEST DONE ---\n')


parser = argparse.ArgumentParser(description='Pick position fine-tuner')
parser.add_argument('--s2', type=int, default=0, help='S2 adjustment (+ = lift arm up, - = lower)')
parser.add_argument('--s3', type=int, default=0, help='S3 adjustment (elbow extension)')
parser.add_argument('--s5', type=int, default=0, help='S5 adjustment (wrist pitch)')
parser.add_argument('--s6', type=int, default=0, help='S6 adjustment (+ = shift right, - = left)')
parser.add_argument('--test',  action='store_true', help='Test current pick position')
parser.add_argument('--save',  action='store_true', help='Save adjusted pick to agent')
parser.add_argument('--show',  action='store_true', help='Show current pick_table values')
args = parser.parse_args()

# Health check
try:
    h = requests.get(PI+'/health', timeout=5).json()
    print(f'Agent: xarm={h.get("xarm")}  sim={h.get("xarm_simulation")}')
except Exception as e:
    print(f'AGENT OFFLINE: {e}'); sys.exit(1)

# Apply adjustments
adjusted = dict(PICK_TABLE)
if args.s2: adjusted[2] = max(100, min(900, adjusted[2] + args.s2))
if args.s3: adjusted[3] = max(100, min(900, adjusted[3] + args.s3))
if args.s5: adjusted[5] = max(100, min(900, adjusted[5] + args.s5))
if args.s6: adjusted[6] = max(100, min(900, adjusted[6] + args.s6))

print(f'\nBase pick_table:    {show(PICK_TABLE)}')
print(f'Adjusted:           {show(adjusted)}')

if args.show:
    sys.exit(0)

if args.test or any([args.s2, args.s3, args.s5, args.s6]):
    test_pick(adjusted)

if args.save:
    print('Saving adjusted pick_table to agent...')
    r = save_named_position('pick_table', adjusted)
    print(f'Save result: {r}')
    print(f'New pick_table: {show(adjusted)}')

if not any(vars(args).values()):
    print('\nUsage examples:')
    print('  python tune_pick.py --test           # test current pick_table')
    print('  python tune_pick.py --s2 -20 --test  # lower arm 20 units, test')
    print('  python tune_pick.py --s6 +30 --test  # shift right 30 units, test')
    print('  python tune_pick.py --s2 -20 --save  # lower arm and save it')
    print()
    print('Servo guide (for pick adjustment):')
    print('  S2 (shoulder): HIGHER value = arm lifts UP, LOWER = goes DOWN toward table')
    print('  S3 (elbow):    HIGHER = extend further forward')
    print('  S5 (wrist):    HIGHER = wrist tilts down more')
    print('  S6 (rotation): HIGHER = shifts RIGHT, LOWER = shifts LEFT')

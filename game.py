import pygame
from board import Board
from piece import Piece
from keybinds import Keybinds
import random
from math import log
from movegen import Movegen, generate, find_path
from dellacherie import SPRINT_WEIGHTS, VS_WEIGHTS, apply_placement, board_score, attack_for


class Game:
    SPINS = ['', 'Single', 'Double', 'Triple', 'Tetris']
    def __init__(self, window_w, window_h, x, player, mode, queue, opponent=None, keybinds=None):
        self.w = window_w
        self.h = window_h
        self.board = Board(self.w, self.h, x, 280,
                           3, 4, 'black', 'white')
        self.hold = None
        self.can_hold = True
        self.queue = queue
        self.current = Piece(self.queue.pieces[0], current=True)
        self.queue_pos = 1
        self.garbage_queue_pos = 0
        self.soft_dropping = False
        self.locked_out = False
        self.pieces = 0
        self.reset_time = 0
        self.start_time = 0
        self.key_presses = 0
        self.lines_cleared = 0
        self.end_time = 0
        self.resetting = True
        self.reset_animation_done = False
        self.spin_type = ''
        self.last_input = None
        self.force_spin = False
        self.player = player
        self.last_lines_cleared = 0
        self.mode = mode
        self.garbage = []
        self.opponent = opponent
        self.combo = 0
        self.b2b = 0
        self.attack = 0
        self.last_attack = 0
        self.pc = False
        self.final_time = 0

        self.KEYBINDS = keybinds if keybinds else dict(Keybinds.DEFAULTS[player])

    def place_random(self):
        mg = Movegen(self.board.matrix)
        placement = random.choice(mg.generate(self.current.type))
        path = mg.path(placement)
        for input in reversed(path):
            self.apply_input(input)
        self.apply_input('hd')

    def plan_dellacherie(self):
        if self.locked_out or self.resetting or (self.mode == 'bot' and self.opponent.locked_out):
            return []
        upcoming = [self.current.type] + self.queue.pieces[self.queue_pos:self.queue_pos + 5]
        hold_type = self.hold.type if self.hold else None
        if (self.mode == 'sprint'):
            result = self.beam_search(self.board.matrix, hold_type, upcoming,
                                  width=3, depth=2, can_hold=self.can_hold)
        else:
            result = self.beam_search(self.board.matrix, hold_type, upcoming,
                                      width=5, depth=3, can_hold=self.can_hold)
        if result is None:
            return []
        use_hold, placement = result

        inputs = ['hold'] if use_hold else []
        inputs += list(reversed(find_path(self.board.matrix, placement)))
        inputs.append('hd')
        return inputs

    def place_dellacherie(self):
        for move in self.plan_dellacherie():
            self.apply_input(move)

    def beam_search(self, matrix, hold, queue, width, depth, can_hold=True):
        W = SPRINT_WEIGHTS if self.mode == 'sprint' else VS_WEIGHTS
        beam = [(0, 0, matrix, hold, 0, self.lines_cleared, self.combo, self.b2b, None)]
        best = None
        for layer in range(depth):
            children = []
            for _, past, board, held, i, lines, combo, b2b, first in beam:
                if i >= len(queue):
                    continue
                options = [(queue[i], held, i + 1, False)]
                if can_hold or layer > 0:
                    if held is None:
                        if i + 1 < len(queue):
                            options.append((queue[i + 1], queue[i], i + 2, True))
                    elif held != queue[i]:
                        options.append((held, queue[i], i + 1, True))
                for piece, new_hold, j, used in options:
                    next_piece = queue[j] if j < len(queue) else None
                    for state in generate(board, piece):
                        new_board, move_score, cleared, new_combo, new_b2b = apply_placement(
                            board, state, W, lines, self.mode, next_piece, combo, b2b)
                        total = past + move_score
                        value = total + board_score(new_board, W, open_col9=self.mode != 'bot')
                        children.append((value, total, new_board, new_hold, j, lines + cleared,
                                         new_combo, new_b2b, first if first else (used, state)))
            if not children:
                break
            children.sort(key=lambda node: node[0], reverse=True)
            beam = children[:width]
            best = beam[0]
        return best[8] if best else None

    def move(self, direction):  # 'left' or 'right'
        self.current.x += -1 if direction == 'left' else 1
        if self.current.collide(self.board.matrix, direction):
            self.last_input = direction

    def rotate(self, direction):  # 'cw', 'ccw' or '180'
        self.current.rotation += {'cw': -1, 'ccw': 1, '180': 2}[direction]
        if direction == '180':
            self.force_spin = False
            failed = self.current.collide(self.board.matrix, '180')
        else:
            self.force_spin, failed = self.current.collide(self.board.matrix, direction)
        if not failed:
            self.last_input = direction

    def hold_piece(self):
        if self.can_hold:
            self._hold()
            self.can_hold = False
            self.last_input = 'hold'

    def hard_drop(self):
        # self.mg.generate(self.current.type)
        # self.mg.path(self.current)

        self.drop()
        self.board.matrix, self.spin_type = self.current.lock_piece(self.board.matrix)
        self.current = Piece(self.queue.pieces[self.queue_pos])
        self.current.current = True
        self.queue_pos += 1
        if len(self.queue.pieces) - self.queue_pos < 6:
            self.queue.generate_bag()
        self.can_hold = True
        self.last_lines_cleared = self.clear_lines()
        # if self.spin_type != 'none' and self.last_lines_cleared > 0:
        # self.spin_type = f'{self.spin_type}'
        if self.force_spin and self.spin_type[:4] == 'Mini':
            self.spin_type = self.spin_type[5:]
        if not (self.last_input in ('cw', 'ccw', '180')):
            self.spin_type = ''
        # if self.player == 1:
        # print(self.last_input)
        self.lines_cleared += self.last_lines_cleared
        # self.last_input = 'hd'
        self.pieces += 1
        if self.last_lines_cleared > 0:
            self.pc = True
            for row in self.board.matrix:
                if row != [None for _ in range(10)]:
                    self.pc = False
            # print(self.spin_type)
            self.last_attack = self.calculate_attack(self.last_lines_cleared, self.spin_type)
            self.attack += self.last_attack
            self.combo += 1
        else:
            self.combo = 0
            self.last_attack = 0
        if self.mode != 'sprint':
            self.handle_garbage()
        self.locked_out = self.current.test_lockout(self, self.board.matrix)
        # self.mg.generate(self.current.type)
        if self.locked_out or self.mode in ('bot', 'versus') and self.opponent.locked_out:
            self.locked_out = True
            self.final_time = pygame.time.get_ticks() - self.start_time

    def apply_input(self, action):
        self.key_presses += 1
        if action in ('left', 'right'):
            self.move(action)
        elif action in ('cw', 'ccw', '180'):
            self.rotate(action)
        elif action == 'sd':
            self.drop()
        elif action == 'hold':
            self.hold_piece()
        elif action == 'hd':
            self.hard_drop()


    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r and self.reset_animation_done:
                self._reset()
            if not self.locked_out and not self.resetting:
                if event.key == pygame.K_q:
                    self.place_random()
                if event.key == pygame.K_1:
                    self.place_dellacherie()
                if event.key == self.KEYBINDS['hold']:
                    # self.key_presses += 1
                    self.hold_piece()
                if event.key == self.KEYBINDS['cw']:
                    self.rotate('cw')
                    # self.key_presses += 1
                if event.key == self.KEYBINDS['ccw']:
                    self.rotate('ccw')
                    # self.key_presses += 1
                if event.key == self.KEYBINDS['180']:
                    self.rotate('180')
                    # self.key_presses += 1
                if event.key == self.KEYBINDS['sd']:
                    self.soft_dropping = True
                    # self.key_presses += 1
                if event.key == self.KEYBINDS['hd']:
                    self.hard_drop()
                    # self.key_presses += 1


    def _hold(self):
        if self.hold:
            temp = self.hold
            self.hold = self.current
            self.hold.reset_pos()
            self.current = temp
            self.current.current = True
        else:
            self.hold = self.current
            self.hold.reset_pos()
            self.current = Piece(self.queue.pieces[self.queue_pos], current=True)
            self.queue_pos += 1

    def generate_bag(self):
        bag = ['i', 'o', 'j', 'l', 's', 't', 'z']
        random.shuffle(bag)
        self.queue.extend(bag)

    def _reset(self):
        self.resetting = True
        self.board.matrix = [[None for _ in range(10)] for _ in range(40)]
        self.hold = None
        self.can_hold = True
        if self.player == 1:
            self.queue.reset()
        self.current = Piece(self.queue.pieces[0], current=True)
        self.queue_pos = 1
        self.garbage_queue_pos = 0
        self.locked_out = False
        self.pieces = 0
        self.reset_time = pygame.time.get_ticks()
        self.start_time = pygame.time.get_ticks()
        self.key_presses = 0
        self.lines_cleared = 0
        self.reset_animation_done = False
        self.spin_type = ''
        self.last_input = None
        self.force_spin = False
        self.last_lines_cleared = 0
        self.garbage = []
        self.combo = 0
        self.b2b = 0
        self.attack = 0
        self.last_attack = 0

    def drop(self):
        previous_y = None
        while not previous_y == self.current.y:
            previous_y = self.current.y
            self.current.y += 1
            self.current.collide(self.board.matrix, 'sd')
            # print(previous_y)
            # print(self.current.y)
            if previous_y != self.current.y:
                self.last_input = 'sd'
                # print('hi')

    def clear_lines(self):
        cleared_lines = 0
        for index, row in enumerate(self.board.matrix):
            # print(all(item is not None for item in row))
            if all(item is not None for item in row):
                cleared_lines += 1
                self.board.matrix.pop(index)
                self.board.matrix.insert(0, [None for _ in range(10)])

        return cleared_lines

    def calculate_attack(self, lines, clear):
        attack, _, self.b2b = attack_for(lines, clear, self.combo, self.b2b, self.pc)
        return attack

    def handle_garbage(self):
        attack = self.last_attack
        while attack > 0: # and self.player > 1:
            if self.garbage:
                if attack > self.garbage[0]:
                    attack -= self.garbage.pop(0)
                else:
                    self.garbage[0] -= attack
                    attack = 0
            else:
                self.opponent.garbage.append(attack)
                attack = 0

        # Receive garbage
        if self.garbage and self.last_lines_cleared == 0:
            if len(self.garbage) > 0 and self.garbage[0] == 0:
                self.garbage.pop(0)
            received = 0
            while self.garbage and received < 8:
                self.garbage_queue_pos += 1
                if self.garbage_queue_pos >= len(self.queue.garbage_cols):
                    self.queue.garbage_cols.append(random.randint(0, 9))
                    self.queue.garbage_cols.append(random.randint(0, 9))
                for _ in range(self.garbage[0]):
                    if received == 8:
                        break
                    self.board.matrix.pop(0)
                    self.board.matrix.append(['g' for _ in range(10)])
                    self.board.matrix[39][self.queue.garbage_cols[self.garbage_queue_pos]] = None
                    self.garbage[0] -= 1
                    if self.garbage[0] == 0:
                        self.garbage.pop(0)
                    received += 1

class MovementHandler:
    DAS = 75
    ARR = 0
    def __init__(self, das=DAS, arr=ARR):
        self.DAS = das
        self.ARR = arr
        self.held_dir = None
        self.press_time = 0
        self.last_move = 0
        self.instant = (self.ARR == 0)

    def handle_event(self, event, game):
        if not game.locked_out:
            if event.type == pygame.KEYDOWN:
                if event.key == game.KEYBINDS['left']:
                    if not game.resetting:
                        game.current.x -= 1
                    self.held_dir = 'left'
                    self.press_time = pygame.time.get_ticks()
                    self.last_move = self.press_time
                    game.last_input = 'left' if game.current.collide(game.board.matrix, 'left') else game.last_input
                    game.key_presses += 1
                elif event.key == game.KEYBINDS['right']:
                    if not game.resetting:
                        game.current.x += 1
                    self.held_dir = 'right'
                    self.press_time = pygame.time.get_ticks()
                    self.last_move = self.press_time
                    game.last_input = 'right' if game.current.collide(game.board.matrix, 'right') else game.last_input
                    game.key_presses += 1
            elif event.type == pygame.KEYUP:
                if event.key == game.KEYBINDS['sd']:
                    game.soft_dropping = False
                if event.key in (game.KEYBINDS['left'], game.KEYBINDS['right']):
                    if (event.key == game.KEYBINDS['left'] and self.held_dir == 'left') or \
                            (event.key == game.KEYBINDS['right'] and self.held_dir == 'right'):
                        self.held_dir = None

    def update(self, game):
        if game.soft_dropping:
            game.drop()
        if self.held_dir is None:
            return
        # print(self.held_dir)
        now = pygame.time.get_ticks()
        if now - self.press_time < self.DAS:
            return
        if now - self.last_move > self.ARR:
            previous_x = None
            while not previous_x == game.current.x:
                previous_x = game.current.x
                if not game.resetting:
                    game.current.x += 1 if self.held_dir == 'right' else -1
                game.current.collide(game.board.matrix, self.held_dir)
                if game.soft_dropping:
                    game.drop()
                if not self.instant:
                    break
            self.last_move = now

class SharedQueue:
    def __init__(self):
        self.pieces = []
        self.generate_bag()
        self.garbage_cols = []

    def generate_bag(self):
        bag = ['i', 'o', 'j', 'l', 's', 't', 'z']
        random.shuffle(bag)
        self.pieces.extend(bag)

    def reset(self):
        self.pieces = []
        self.garbage_cols = []
        self.generate_bag()
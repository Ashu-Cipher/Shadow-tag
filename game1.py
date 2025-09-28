import pygame
import random
import time
import math
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
from enum import Enum

# Initialize Pygame
pygame.init()

# Constants
SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 800
MAP_WIDTH = 800
MAP_HEIGHT = 600
UI_PANEL_WIDTH = 400

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GREEN = (0, 255, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
LIGHT_GRAY = (200, 200, 200)
FOREST_GREEN = (34, 139, 34)
BROWN = (139, 69, 19)
PURPLE = (128, 0, 128)
ORANGE = (255, 165, 0)
CYAN = (0, 255, 255)

class GameState(Enum):
    LOBBY = "lobby"
    HIDING = "hiding"
    SEEKING = "seeking"
    ENDED = "ended"

class PlayerRole(Enum):
    HIDER = "hider"
    SEEKER = "seeker"

@dataclass
class Position:
    x: float
    y: float
    
    def distance_to(self, other: 'Position') -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)

class Player:
    def __init__(self, player_id: str, name: str, position: Position, color: Tuple[int, int, int], is_human: bool = False):
        self.id = player_id
        self.name = name
        self.position = position
        self.role = PlayerRole.HIDER
        self.is_hidden = False
        self.is_alive = True
        self.color = color
        self.last_pulse_time = 0
        self.sprint_cooldown = 0
        self.speed = 1.5
        self.size = 10
        self.is_human = is_human
        self.target_position = position  # For AI movement

class HidingSpot:
    def __init__(self, position: Position, radius: float, concealment_level: float, spot_type: str):
        self.position = position
        self.radius = radius
        self.concealment_level = concealment_level
        self.spot_type = spot_type
        self.color = self._get_color()
    
    def _get_color(self):
        colors = {
            "bush": FOREST_GREEN,
            "tree": BROWN,
            "building": GRAY,
            "rock": DARK_GRAY
        }
        return colors.get(self.spot_type, GREEN)
    
    def is_player_hidden(self, player_pos: Position) -> bool:
        return self.position.distance_to(player_pos) <= self.radius

class Button:
    def __init__(self, x: int, y: int, width: int, height: int, text: str, color: Tuple[int, int, int]):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.font = pygame.font.Font(None, 24)
        self.is_hovered = False
    
    def draw(self, screen: pygame.Surface):
        color = (min(255, self.color[0] + 30), min(255, self.color[1] + 30), min(255, self.color[2] + 30)) if self.is_hovered else self.color
        pygame.draw.rect(screen, color, self.rect)
        pygame.draw.rect(screen, BLACK, self.rect, 2)
        
        text_surface = self.font.render(self.text, True, BLACK)
        text_rect = text_surface.get_rect(center=self.rect.center)
        screen.blit(text_surface, text_rect)
    
    def is_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)
    
    def update_hover(self, pos: Tuple[int, int]):
        self.is_hovered = self.rect.collidepoint(pos)

class GameMap:
    def __init__(self, name: str):
        self.name = name
        self.width = MAP_WIDTH
        self.height = MAP_HEIGHT
        self.hiding_spots: List[HidingSpot] = []
        self._generate_map()
    
    def _generate_map(self):
        # Generate different types of hiding spots
        spot_types = ["bush", "tree", "building", "rock"]
        
        for _ in range(15):
            x = random.uniform(40, self.width - 40)
            y = random.uniform(40, self.height - 40)
            radius = random.uniform(30, 50)
            concealment = random.uniform(0.8, 1.0)
            spot_type = random.choice(spot_types)
            
            # Ensure spots don't overlap too much
            valid_position = True
            for existing_spot in self.hiding_spots:
                if existing_spot.position.distance_to(Position(x, y)) < 80:
                    valid_position = False
                    break
            
            if valid_position:
                self.hiding_spots.append(HidingSpot(Position(x, y), radius, concealment, spot_type))
    
    def draw(self, screen: pygame.Surface):
        # Draw background
        screen.fill((50, 120, 50))  # Grass green
        
        # Draw hiding spots
        for spot in self.hiding_spots:
            if spot.spot_type == "building":
                # Draw building as rectangle
                rect = pygame.Rect(spot.position.x - spot.radius, spot.position.y - spot.radius, 
                                 spot.radius * 2, spot.radius * 2)
                pygame.draw.rect(screen, spot.color, rect)
                pygame.draw.rect(screen, BLACK, rect, 2)
                
                # Add door
                door_rect = pygame.Rect(spot.position.x - 8, spot.position.y + spot.radius - 20, 16, 20)
                pygame.draw.rect(screen, BROWN, door_rect)
            else:
                # Draw other spots as circles
                pygame.draw.circle(screen, spot.color, 
                                 (int(spot.position.x), int(spot.position.y)), 
                                 int(spot.radius))
                if spot.spot_type == "tree":
                    # Add trunk
                    trunk_rect = pygame.Rect(spot.position.x - 5, spot.position.y + spot.radius - 15, 10, 15)
                    pygame.draw.rect(screen, BROWN, trunk_rect)

class PulseChaseGame:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Pulse Chase - Interactive Hide and Seek")
        self.clock = pygame.time.Clock()
        self.running = True
        
        # Game state
        self.players: Dict[str, Player] = {}
        self.game_state = GameState.LOBBY
        self.current_map = GameMap("Whispering Woods")
        self.round_duration = 30  # 45 seconds
        self.hiding_duration = 10  # 10 seconds
        self.start_time = 0
        self.seeker_id: Optional[str] = None
        self.human_player_id = "human"
        
        # UI elements
        self.font_large = pygame.font.Font(None, 36)
        self.font_medium = pygame.font.Font(None, 24)
        self.font_small = pygame.font.Font(None, 18)
        
        # Buttons
        self.start_button = Button(850, 100, 120, 40, "Start Game", GREEN)
        self.add_bot_button = Button(850, 150, 120, 40, "Add Bot", BLUE)
        self.pulse_button = Button(850, 500, 120, 40, "Scanner Pulse", RED)
        
        # Player colors
        self.player_colors = [CYAN, RED, GREEN, PURPLE, ORANGE, YELLOW]
        
        # Sound effects simulation
        self.pulse_sound_timer = 0
        self.winner_message = ""
        
        # Mouse interaction
        self.target_position = None
        
        # Initialize with human player
        self._add_human_player()
    
    def _add_human_player(self):
        x = random.uniform(100, MAP_WIDTH - 150)
        y = random.uniform(100, MAP_HEIGHT - 150)
        self.players[self.human_player_id] = Player(
            self.human_player_id, "YOU", Position(x, y), CYAN, is_human=True
        )
    
    def _add_bot_player(self):
        if len(self.players) >= 5:
            return False
        
        bot_names = ["Alice", "Bob", "Charlie", "Diana", "Eve"]
        used_names = [p.name for p in self.players.values()]
        available_names = [name for name in bot_names if name not in used_names]
        
        if not available_names:
            return False
        
        name = random.choice(available_names)
        bot_id = f"bot_{len(self.players)}"
        x = random.uniform(50, MAP_WIDTH - 50)
        y = random.uniform(50, MAP_HEIGHT - 50)
        color = self.player_colors[len(self.players) % len(self.player_colors)]
        
        self.players[bot_id] = Player(bot_id, name, Position(x, y), color, is_human=False)
        return True
    
    def handle_events(self):
        mouse_pos = pygame.mouse.get_pos()
        
        # Update button hover states
        self.start_button.update_hover(mouse_pos)
        self.add_bot_button.update_hover(mouse_pos)
        self.pulse_button.update_hover(mouse_pos)
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left click
                    # Check UI buttons first
                    if mouse_pos[0] >= MAP_WIDTH:  # Clicking in UI area
                        if self.start_button.is_clicked(mouse_pos) and self.game_state == GameState.LOBBY:
                            self.start_game()
                        elif self.add_bot_button.is_clicked(mouse_pos) and self.game_state == GameState.LOBBY:
                            self._add_bot_player()
                        elif self.pulse_button.is_clicked(mouse_pos) and self.game_state == GameState.SEEKING:
                            self.use_scanner_pulse()
                    else:  # Clicking in game area
                        # Move human player
                        if self.game_state in [GameState.HIDING, GameState.SEEKING]:
                            if mouse_pos[0] < MAP_WIDTH and mouse_pos[1] < MAP_HEIGHT:
                                self.target_position = Position(mouse_pos[0], mouse_pos[1])
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and self.game_state == GameState.SEEKING:
                    self.use_scanner_pulse()
                elif event.key == pygame.K_r and self.game_state == GameState.ENDED:
                    self.reset_game()
        
        # Handle continuous movement with WASD
        if self.game_state in [GameState.HIDING, GameState.SEEKING]:
            self._handle_keyboard_movement()
    
    def _handle_keyboard_movement(self):
        keys = pygame.key.get_pressed()
        human_player = self.players.get(self.human_player_id)
        
        if not human_player or not human_player.is_alive:
            return
        
        dx, dy = 0, 0
        speed = human_player.speed
        
        # Speed boost for seeker or when sprinting
        if human_player.role == PlayerRole.SEEKER:
            speed *= 1.3
        elif keys[pygame.K_LSHIFT]:  # Sprint for hiders
            speed *= 1.5
        
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy = -speed
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy = speed
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx = -speed
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx = speed
        
        if dx != 0 or dy != 0:
            new_x = max(human_player.size, min(MAP_WIDTH - human_player.size, human_player.position.x + dx))
            new_y = max(human_player.size, min(MAP_HEIGHT - human_player.size, human_player.position.y + dy))
            human_player.position = Position(new_x, new_y)
            self.target_position = None  # Cancel mouse movement
    
    def start_game(self):
        if len(self.players) < 2:
            return
        
        # Reset all players
        for player in self.players.values():
            player.is_alive = True
            player.is_hidden = False
            player.role = PlayerRole.HIDER
            player.last_pulse_time = 0
        
        # Select random seeker
        self.seeker_id = random.choice(list(self.players.keys()))
        self.players[self.seeker_id].role = PlayerRole.SEEKER
        
        self.game_state = GameState.HIDING
        self.start_time = time.time()
        self.target_position = None
    
    def use_scanner_pulse(self):
        human_player = self.players.get(self.human_player_id)
        if (not human_player or 
            human_player.role != PlayerRole.SEEKER or 
            self.game_state != GameState.SEEKING):
            return
        
        current_time = time.time()
        if current_time - human_player.last_pulse_time < 10.0:  # 10 second cooldown
            return
        
        human_player.last_pulse_time = current_time
        self.pulse_sound_timer = current_time + 1.0
    
    def update_game_logic(self):
        if self.game_state == GameState.HIDING:
            elapsed = time.time() - self.start_time
            if elapsed >= self.hiding_duration:
                self.game_state = GameState.SEEKING
                self.start_time = time.time()
        
        elif self.game_state == GameState.SEEKING:
            elapsed = time.time() - self.start_time
            if elapsed >= self.round_duration:
                self.end_game("HIDERS WIN! Time ran out!")
                return
            
            self._check_tags()
            self._update_hiding_status()
            
            # Check win condition
            alive_hiders = [p for p in self.players.values() 
                          if p.role == PlayerRole.HIDER and p.is_alive]
            if not alive_hiders:
                self.end_game("SEEKER WINS! All hiders caught!")
        
        # Update player movements
        self._update_player_movements()
    
    def _update_player_movements(self):
        # Move human player towards target
        human_player = self.players.get(self.human_player_id)
        if human_player and self.target_position and human_player.is_alive:
            dx = self.target_position.x - human_player.position.x
            dy = self.target_position.y - human_player.position.y
            distance = math.sqrt(dx*dx + dy*dy)
            
            if distance > 5:  # Move towards target
                speed = human_player.speed
                if human_player.role == PlayerRole.SEEKER:
                    speed *= 1.3
                
                dx = (dx / distance) * speed
                dy = (dy / distance) * speed
                
                new_x = max(human_player.size, min(MAP_WIDTH - human_player.size, human_player.position.x + dx))
                new_y = max(human_player.size, min(MAP_HEIGHT - human_player.size, human_player.position.y + dy))
                human_player.position = Position(new_x, new_y)
            else:
                self.target_position = None  # Reached target
        
        # Move AI players
        for player in self.players.values():
            if not player.is_human and player.is_alive:
                self._move_ai_player(player)
    
    def _move_ai_player(self, player: Player):
        if player.role == PlayerRole.SEEKER:
            # AI seeker behavior - hunt nearest hider
            alive_hiders = [p for p in self.players.values() 
                          if p.role == PlayerRole.HIDER and p.is_alive]
            if alive_hiders:
                target = min(alive_hiders, key=lambda h: h.position.distance_to(player.position))
                dx = target.position.x - player.position.x
                dy = target.position.y - player.position.y
                distance = math.sqrt(dx*dx + dy*dy)
                
                if distance > 0:
                    speed = player.speed * 1.3  # Seeker speed boost
                    dx = (dx / distance) * speed
                    dy = (dy / distance) * speed
                    
                    new_x = max(player.size, min(MAP_WIDTH - player.size, player.position.x + dx))
                    new_y = max(player.size, min(MAP_HEIGHT - player.size, player.position.y + dy))
                    player.position = Position(new_x, new_y)
        else:
            # AI hider behavior - find cover or run from seeker
            if not player.is_hidden:
                seeker = self.players.get(self.seeker_id)
                if seeker:
                    seeker_distance = seeker.position.distance_to(player.position)
                    
                    if seeker_distance < 100:  # Run from seeker
                        dx = player.position.x - seeker.position.x
                        dy = player.position.y - seeker.position.y
                        distance = math.sqrt(dx*dx + dy*dy)
                        
                        if distance > 0:
                            dx = (dx / distance) * player.speed * 1.5  # Sprint away
                            dy = (dy / distance) * player.speed * 1.5
                    else:  # Move to nearest hiding spot
                        nearest_spot = min(self.current_map.hiding_spots, 
                                         key=lambda spot: spot.position.distance_to(player.position))
                        dx = nearest_spot.position.x - player.position.x
                        dy = nearest_spot.position.y - player.position.y
                        distance = math.sqrt(dx*dx + dy*dy)
                        
                        if distance > 0:
                            dx = (dx / distance) * player.speed
                            dy = (dy / distance) * player.speed
                    
                    new_x = max(player.size, min(MAP_WIDTH - player.size, player.position.x + dx))
                    new_y = max(player.size, min(MAP_HEIGHT - player.size, player.position.y + dy))
                    player.position = Position(new_x, new_y)
    
    def _check_tags(self):
        seeker = self.players.get(self.seeker_id)
        if not seeker:
            return
        
        tag_range = 25
        
        for player in self.players.values():
            if (player.role == PlayerRole.HIDER and 
                player.is_alive and 
                seeker.position.distance_to(player.position) <= tag_range):
                player.is_alive = False
    
    def _update_hiding_status(self):
        for player in self.players.values():
            if player.role == PlayerRole.HIDER and player.is_alive:
                player.is_hidden = False
                
                for spot in self.current_map.hiding_spots:
                    if spot.is_player_hidden(player.position):
                        if random.random() < spot.concealment_level:
                            player.is_hidden = True
                            break
    
    def end_game(self, message: str):
        self.game_state = GameState.ENDED
        self.winner_message = message
    
    def reset_game(self):
        self.game_state = GameState.LOBBY
        for player in self.players.values():
            player.is_alive = True
            player.is_hidden = False
            player.role = PlayerRole.HIDER
            player.last_pulse_time = 0
        self.seeker_id = None
        self.target_position = None
    
    def draw_lobby(self):
        # Title
        title = self.font_large.render("PULSE CHASE", True, WHITE)
        self.screen.blit(title, (850, 30))
        
        # Instructions
        instructions = [
            "How to Play:",
            "• Click in game area to move",
            "• Use WASD keys to move",
            "• Hold Shift to sprint (hiders)",
            "• Space bar for scanner pulse",
            "• Hide behind objects!",
            "",
            "Need 2+ players to start"
        ]
        
        for i, instruction in enumerate(instructions):
            color = WHITE if instruction else GRAY
            text = self.font_small.render(instruction, True, color)
            self.screen.blit(text, (850, 80 + i * 18))
        
        # Player list
        y_offset = 250
        players_text = self.font_medium.render("Players:", True, WHITE)
        self.screen.blit(players_text, (850, y_offset))
        
        for i, player in enumerate(self.players.values()):
            color_rect = pygame.Rect(850, y_offset + 30 + i * 25, 20, 20)
            pygame.draw.rect(self.screen, player.color, color_rect)
            pygame.draw.rect(self.screen, WHITE, color_rect, 1)
            
            name_text = player.name + (" (YOU)" if player.is_human else " (BOT)")
            text = self.font_small.render(name_text, True, WHITE)
            self.screen.blit(text, (880, y_offset + 30 + i * 25))
        
        # Buttons
        if len(self.players) >= 2:
            self.start_button.draw(self.screen)
        
        if len(self.players) < 5:
            self.add_bot_button.draw(self.screen)
    
    def draw_game_ui(self):
        # Game timer and phase
        if self.game_state == GameState.HIDING:
            elapsed = time.time() - self.start_time
            remaining = max(0, self.hiding_duration - elapsed)
            timer_text = f"HIDING: {remaining:.1f}s"
            color = YELLOW
            
            # Show hiding tip
            tip_text = "Find a hiding spot!"
            tip_surface = self.font_medium.render(tip_text, True, YELLOW)
            self.screen.blit(tip_surface, (850, 70))
            
        elif self.game_state == GameState.SEEKING:
            elapsed = time.time() - self.start_time
            remaining = max(0, self.round_duration - elapsed)
            timer_text = f"TIME: {remaining:.1f}s"
            color = RED if remaining < 30 else WHITE
            
            # Show role-specific tip
            human_player = self.players.get(self.human_player_id)
            if human_player and human_player.role == PlayerRole.SEEKER:
                tip_text = "Find all hiders! Use scanner pulse!"
                tip_color = RED
            else:
                tip_text = "Stay hidden! Avoid the seeker!"
                tip_color = GREEN
            
            tip_surface = self.font_medium.render(tip_text, True, tip_color)
            self.screen.blit(tip_surface, (850, 70))
        else:
            timer_text = "GAME OVER"
            color = WHITE
        
        timer_surface = self.font_large.render(timer_text, True, color)
        self.screen.blit(timer_surface, (850, 30))
        
        # Player status
        y_offset = 120
        status_title = self.font_medium.render("Players:", True, WHITE)
        self.screen.blit(status_title, (850, y_offset))
        
        y_offset += 30
        for i, player in enumerate(self.players.values()):
            status_color = WHITE
            status_text = player.name
            
            if player.role == PlayerRole.SEEKER:
                status_text += " (SEEKER)"
                status_color = RED
            elif not player.is_alive:
                status_text += " (CAUGHT)"
                status_color = GRAY
            elif player.is_hidden:
                status_text += " (HIDDEN)"
                status_color = GREEN
            
            if player.is_human:
                status_text += " ← YOU"
                status_color = CYAN
            
            text = self.font_small.render(status_text, True, status_color)
            self.screen.blit(text, (850, y_offset + i * 20))
        
        # Scanner pulse controls (only for human seeker)
        human_player = self.players.get(self.human_player_id)
        if (human_player and 
            human_player.role == PlayerRole.SEEKER and 
            self.game_state == GameState.SEEKING):
            
            cooldown_remaining = max(0, 10.0 - (time.time() - human_player.last_pulse_time))
            
            if cooldown_remaining > 0:
                cooldown_text = f"Scanner Pulse: {cooldown_remaining:.1f}s"
                color = GRAY
            else:
                cooldown_text = "Scanner Pulse: READY"
                color = RED
            
            pulse_text = self.font_small.render(cooldown_text, True, color)
            self.screen.blit(pulse_text, (850, 450))
            self.pulse_button.draw(self.screen)
        
        # Movement controls
        controls = [
            "Controls:",
            "• Click to move",
            "• WASD keys",
            "• Shift = sprint",
            "• Space = pulse"
        ]
        
        for i, control in enumerate(controls):
            color = WHITE if i == 0 else LIGHT_GRAY
            text = self.font_small.render(control, True, color)
            self.screen.blit(text, (850, 600 + i * 18))
    
    def draw_players(self):
        current_time = time.time()
        show_pulse = current_time <= self.pulse_sound_timer
        
        for player in self.players.values():
            if not player.is_alive and player.role == PlayerRole.HIDER:
                continue
            
            x, y = int(player.position.x), int(player.position.y)
            
            # Draw player
            if player.role == PlayerRole.SEEKER:
                # Seeker is larger with crown-like shape
                pygame.draw.circle(self.screen, player.color, (x, y), player.size + 5)
                pygame.draw.circle(self.screen, BLACK, (x, y), player.size + 5, 3)
                # Crown points
                for angle in [0, 60, 120, 180, 240, 300]:
                    px = x + math.cos(math.radians(angle)) * (player.size + 8)
                    py = y + math.sin(math.radians(angle)) * (player.size + 8)
                    pygame.draw.circle(self.screen, YELLOW, (int(px), int(py)), 3)
            else:
                # Hider
                if player.is_hidden and not show_pulse:
                    # Hidden players are semi-transparent
                    pygame.draw.circle(self.screen, player.color, (x, y), player.size - 3)
                    pygame.draw.circle(self.screen, GREEN, (x, y), player.size + 3, 2)
                else:
                    pygame.draw.circle(self.screen, player.color, (x, y), player.size)
                    pygame.draw.circle(self.screen, BLACK, (x, y), player.size, 2)
            
            # Highlight human player
            if player.is_human:
                pygame.draw.circle(self.screen, WHITE, (x, y), player.size + 8, 3)
            
            # Draw name
            name_text = self.font_small.render(player.name, True, WHITE)
            name_rect = name_text.get_rect(center=(x, y - player.size - 20))
            
            # Draw background for text
            text_bg = pygame.Rect(name_rect.x - 2, name_rect.y - 1, name_rect.width + 4, name_rect.height + 2)
            pygame.draw.rect(self.screen, BLACK, text_bg)
            self.screen.blit(name_text, name_rect)
            
            # Show pulse effect
            if show_pulse and player.role == PlayerRole.HIDER and player.is_alive:
                for radius in range(player.size + 10, player.size + 30, 5):
                    pygame.draw.circle(self.screen, RED, (x, y), radius, 2)
        
        # Draw movement target for human player
        if self.target_position:
            tx, ty = int(self.target_position.x), int(self.target_position.y)
            pygame.draw.circle(self.screen, WHITE, (tx, ty), 10, 2)
            pygame.draw.circle(self.screen, CYAN, (tx, ty), 5, 2)
    
    def draw_end_screen(self):
        # Winner message
        winner_text = self.font_large.render(self.winner_message, True, WHITE)
        winner_rect = winner_text.get_rect(center=(400, 300))
        
        # Background for text
        bg_rect = pygame.Rect(winner_rect.x - 20, winner_rect.y - 10, winner_rect.width + 40, winner_rect.height + 20)
        pygame.draw.rect(self.screen, BLACK, bg_rect)
        pygame.draw.rect(self.screen, WHITE, bg_rect, 2)
        
        self.screen.blit(winner_text, winner_rect)
        
        # Restart instruction
        restart_text = self.font_medium.render("Press R to restart", True, WHITE)
        restart_rect = restart_text.get_rect(center=(400, 350))
        self.screen.blit(restart_text, restart_rect)
    
    def draw(self):
        self.screen.fill(BLACK)
        
        # Draw game map
        if self.game_state != GameState.LOBBY:
            self.current_map.draw(self.screen)
            self.draw_players()
        
        # Draw UI panel background
        ui_rect = pygame.Rect(MAP_WIDTH, 0, UI_PANEL_WIDTH, SCREEN_HEIGHT)
        pygame.draw.rect(self.screen, DARK_GRAY, ui_rect)
        pygame.draw.line(self.screen, WHITE, (MAP_WIDTH, 0), (MAP_WIDTH, SCREEN_HEIGHT), 2)
        
        # Draw appropriate UI
        if self.game_state == GameState.LOBBY:
            self.draw_lobby()
        elif self.game_state in [GameState.HIDING, GameState.SEEKING]:
            self.draw_game_ui()
        elif self.game_state == GameState.ENDED:
            self.draw_end_screen()
        
        pygame.display.flip()
    
    def run(self):
        while self.running:
            self.handle_events()
            self.update_game_logic()
            self.draw()
            self.clock.tick(60)
        
        pygame.quit()

def main():
    game = PulseChaseGame()
    game.run()

if __name__ == "__main__":
    main()

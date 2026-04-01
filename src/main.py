"""
Farmgame - A Stardew Valley-inspired farming game
Built with Python and Pygame
"""

import sys
import os

# Add parent directory to path to import config
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game import Game

def main():
    """Main entry point for the game"""
    game = Game()
    game.run()

if __name__ == "__main__":
    main()

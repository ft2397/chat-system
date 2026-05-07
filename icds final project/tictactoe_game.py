# tictactoe_game.py - 完整版
import tkinter as tk
from tkinter import messagebox
import json

class TicTacToeGame:
    def __init__(self, my_name, opponent, game_id, my_mark, send_callback):
        """
        my_mark: 'X' 或 'O'
        send_callback: 接收字典参数，发送JSON到服务器
        """
        self.my_name = my_name
        self.opponent = opponent
        self.game_id = game_id
        self.my_mark = my_mark
        self.send = send_callback
        self.window = tk.Toplevel()
        self.window.title(f"井字棋 vs {opponent} ({'X' if my_mark=='X' else 'O'})")
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
        self.buttons = [[None for _ in range(3)] for _ in range(3)]
        self.my_turn = False
        self.create_board()
    
    def create_board(self):
        for i in range(3):
            for j in range(3):
                btn = tk.Button(self.window, text="", font=("Arial", 24), width=3, height=1,
                                command=lambda i=i, j=j: self.on_click(i, j))
                btn.grid(row=i, column=j, padx=2, pady=2)
                self.buttons[i][j] = btn
    
    def on_click(self, i, j):
        if not self.my_turn:
            messagebox.showinfo("提示", "等待对方落子")
            return
        if self.buttons[i][j]["text"] != "":
            messagebox.showinfo("提示", "这个位置已经有棋子了")
            return
        self.my_turn = False
        self.send(json.dumps({"action": "game_move", "game_id": self.game_id, "move": [i, j]}))
        
    
    def set_turn(self, is_my_turn):
        self.my_turn = is_my_turn
        if is_my_turn:
            self.window.title(f"井字棋 vs {self.opponent} (你的回合)")
        else:
            self.window.title(f"井字棋 vs {self.opponent} (等待对方)")
    
    def update_move(self, row, col, mark):
        """ mark 是 'X' 或 'O' """
        self.buttons[row][col].config(text=mark, state=tk.DISABLED, disabledforeground = "black")
    
    def game_over(self, winner_mark):
        if winner_mark in ("draw", None):
            messagebox.showinfo("Game Over", "It's a draw!")
        else:
            if winner_mark == self.my_mark:
                msg = "You won!"
            else:
                msg = "You lost!"
            messagebox.showinfo("Game Over", msg)
        self.window.destroy()
    
    def on_close(self):
        self.window.destroy()

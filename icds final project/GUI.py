#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import threading
import select
from tkinter import *
from tkinter import font
from tkinter import ttk
from chat_utils import *
import json
import requests
import io
from PIL import Image, ImageTk
import socket as sock_mod 
from chat_utils import SERVER, mysend, myrecv
from openai import OpenAI


class GUI:
    def __init__(self, send, recv, sm, s):
        self.Window = Tk()
        self.Window.withdraw()
        self.send = send
        self.recv = recv
        self.sm = sm
        self.socket = s
        self.my_msg = ""
        self.system_msg = ""
        self.current_game = None
        self.image_cache = []
        self.bot_thread = None

    def login(self):
        self.login = Toplevel()
        self.login.title("Login")
        self.login.resizable(width=False, height=False)
        self.login.configure(width=400, height=300)
        self.pls = Label(self.login,
                         text="Please login to continue",
                         justify=CENTER,
                         font="Helvetica 14 bold")
        self.pls.place(relheight=0.15, relx=0.2, rely=0.07)
        self.labelName = Label(self.login,
                               text="Name: ",
                               font="Helvetica 12")
        self.labelName.place(relheight=0.2, relx=0.1, rely=0.2)
        self.entryName = Entry(self.login, font="Helvetica 14")
        self.entryName.place(relwidth=0.4, relheight=0.12,
                             relx=0.35, rely=0.2)
        self.entryName.focus()
        self.go = Button(self.login,
                         text="CONTINUE",
                         font="Helvetica 14 bold",
                         command=lambda: self.goAhead(self.entryName.get()))
        self.go.place(relx=0.4, rely=0.55)
        self.Window.mainloop()

    def goAhead(self, name):
        if len(name) > 0:
            msg = json.dumps({"action": "login", "name": name})
            self.send(msg)
            response = json.loads(self.recv())
            if response["status"] == 'ok':
                self.login.destroy()
                self.sm.set_state(S_LOGGEDIN)
                self.sm.set_myname(name)
                self.layout(name)
                self.sm.set_myname(name)
                self.textCons.config(state=NORMAL)
                self.textCons.insert(END, menu + "\n\n")
                self.textCons.config(state=DISABLED)
                self.textCons.see(END)
                # 启动后台接收线程
                process = threading.Thread(target=self.proc)
                process.daemon = True
                process.start()

    def layout(self, name):
        self.name = name
        self.Window.deiconify()
        self.Window.title("CHATROOM")
        self.Window.resizable(width=False, height=False)
        self.Window.configure(width=470, height=550, bg="#17202A")
        self.labelHead = Label(self.Window,
                               bg="#17202A",
                               fg="#EAECEE",
                               text=self.name,
                               font="Helvetica 13 bold",
                               pady=5)
        self.labelHead.place(relwidth=1)
        self.line = Label(self.Window, width=450, bg="#ABB2B9")
        self.line.place(relwidth=1, rely=0.07, relheight=0.012)
        self.textCons = Text(self.Window,
                             width=20, height=2,
                             bg="#17202A", fg="#EAECEE",
                             font="Helvetica 14", padx=5, pady=5)
        self.textCons.place(relheight=0.725, relwidth=1, rely=0.08)
        self.labelBottom = Frame(self.Window, bg="#ABB2B9")
        self.labelBottom.place(relwidth=1, relheight=0.195, rely=0.805)
        self.entryMsg = Entry(self.labelBottom,
                              bg="#2C3E50", fg="#EAECEE",
                              font="Helvetica 13",
                              relief=FLAT,
                              insertbackground="#EAECEE")
        self.entryMsg.place(relwidth=0.66, relheight=0.34,
                            rely=0.12, relx=0.03)
        self.entryMsg.focus()
        self.buttonEmoji = Button(self.labelBottom, text="😀", font="Helvetica 13", 
                                  bg="#D5DBDB",
                                  relief=FLAT,
                                  command=self.show_emoji_picker)
        self.buttonEmoji.place(relx=0.71, rely=0.12, relheight=0.34, relwidth=0.10)
        
        self.buttonMsg = Button(self.labelBottom,
                                text="Send",
                                font="Helvetica 10 bold",
                                bg="#5DADE2",
                                fg="#000000",
                                relief=FLAT,
                                command=lambda: self.sendButton(self.entryMsg.get()))
        self.inviteBtn = Button(self.labelBottom, text="🎮 邀请游戏",
                                font="Helvetica 10 bold",
                                bg="#D5DBDB",
                                relief=FLAT,
                                command=self.invite_game)
        self.buttonBot = Button(self.labelBottom, text="🤖 ChatBot",
                                font="Helvetica 10 bold",
                                bg="#AED6F1",
                                relief=FLAT,
                                command=self.connect_chatbot)
        self.buttonSum = Button(self.labelBottom, text="Summary", font="Helvetica 10 bold", 
                                bg="#F5B041", # 给它一个稍微不同的颜色（橙黄色）
                                relief=FLAT,
                                command=self.generate_chat_summary)
        self.buttonSum.place(relx=0.52, rely=0.56, relheight=0.30, relwidth=0.21)
        self.inviteBtn.place(relx=0.03, rely=0.56,
                             relheight=0.30, relwidth=0.22)
        self.buttonBot.place(relx=0.275, rely=0.56, relheight=0.30, relwidth=0.22)
        self.buttonMsg.place(relx=0.83, rely=0.12,
                             relheight=0.34, relwidth=0.14)
        self.textCons.config(cursor="arrow")
        scrollbar = Scrollbar(self.textCons)
        scrollbar.place(relheight=1, relx=0.974)
        scrollbar.config(command=self.textCons.yview)
        self.textCons.config(state=DISABLED)
        self.buttonEmotion = Button(self.labelBottom, text="Mood", font="Helvetica 10 bold", 
                                    bg="#58D68D", # 给它一个清新的绿色
                                    relief=FLAT,
                                    command=self.analyze_emotion)
        self.buttonEmotion.place(relx=0.76, rely=0.56, relheight=0.30, relwidth=0.21)

    def connect_chatbot(self):
        if self.sm.get_state() == S_CHATTING:
            self._show_system_msg("当前已经在聊天中，请先发送 bye 退出当前聊天。")
            return
        self.my_msg = "c ChatBot"

    def show_emoji_picker(self):
        # 创建一个置顶的表情面板小窗口
        emoji_window = Toplevel(self.Window)
        emoji_window.title("Emojis")
        emoji_window.geometry("260x160")
        emoji_window.resizable(False, False)
        emoji_window.attributes('-topmost', True) # 确保窗口不会被聊天主界面挡住
        
        # 精选常用的 Emoji 列表
        emojis = [
            '😀', '😂', '😍', '😭', '😡', 
            '👍', '🙏', '🎉', '💔', '🤔', 
            '😎', '🔥', '👀', '✨', '👋'
        ]
        
        # 使用 Grid 布局把表情像九宫格一样排列出来
        row, col = 0, 0
        for emoji in emojis:
            # 注意这里的 lambda e=emoji，用于确保按钮绑定正确的表情符号
            btn = Button(emoji_window, text=emoji, font=("Helvetica", 16),
                         command=lambda e=emoji: self.insert_emoji(e))
            btn.grid(row=row, column=col, padx=5, pady=5)
            
            col += 1
            if col > 4: # 每行最多放 5 个表情，然后换行
                col = 0
                row += 1

    def insert_emoji(self, emoji):
        # 将选中的 Emoji 插入到当前输入框的光标位置或最后
        self.entryMsg.insert(END, emoji)

    def generate_chat_summary(self):
        # 1. 获取当前屏幕上的所有聊天记录
        chat_history = self.textCons.get("1.0", END).strip()
        if len(chat_history) < 10:
            self._show_system_msg("Not enough chat history yet. Please chat a bit more before generating a summary.")
            return

        # 2. 提示用户正在生成
        self._show_system_msg("Generating English keywords and summary with the NLP model. Please wait...")
        
        # 3. 开启后台线程调用 AI，防止界面卡死
        threading.Thread(target=self._nlp_api_call, args=(chat_history,), daemon=True).start()
    
    def _nlp_api_call(self, chat_history):
        try:
            client = OpenAI(
                api_key='sk-72dc44468b874146ae058c087e287da0',
                base_url='https://api.deepseek.com' 
            )
            
            # 为了防止超过模型长度限制，截取最后的 2000 个字符
            history_to_send = chat_history[-2000:]
            
            prompt = (
                "You are an NLP text analysis assistant. Analyze the following chat history.\n"
                "Respond in English only.\n"
                "Please complete two tasks:\n"
                "1. Extract 3-5 core keywords.\n"
                "2. Write a short summary of about 50 words.\n"
                "Use this format:\n"
                "Keywords: ...\n"
                "Summary: ...\n\n"
                f"Chat history:\n\n{history_to_send}"
            )
            
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}]
            )
            
            result_text = response.choices[0].message.content
            
            # 使用 Tkinter 的 after 方法确保在主线程更新 UI（非常安全）
            self.Window.after(0, lambda: self._display_summary(result_text))
            
        except Exception as e:
            error_msg = f"NLP summary generation failed: {e}"
            self.Window.after(0, lambda: self._show_system_msg(error_msg))

    def _display_summary(self, text):
        self.textCons.config(state=NORMAL)
        self.textCons.insert(END, f"\n========== 📊 NLP Chat Summary ==========\n{text}\n==========================================\n\n")
        self.textCons.config(state=DISABLED)
        self.textCons.see(END)
        
    def _show_system_msg(self, msg):
        self.textCons.config(state=NORMAL)
        self.textCons.insert(END, f"\n[System] {msg}\n\n")
        self.textCons.config(state=DISABLED)
        self.textCons.see(END)
    # ==========================================
    def analyze_emotion(self):
        # 1. 获取当前聊天记录
        chat_history = self.textCons.get("1.0", END).strip()
        if len(chat_history) < 5:
            self._show_system_msg("Not enough chat history yet. Please chat a bit more before analyzing mood.")
            return

        # 2. 提示用户正在分析
        self._show_system_msg("Analyzing the current chat mood in English. Please wait...")
        
        # 3. 开启后台线程调用 AI，防止界面卡死
        threading.Thread(target=self._emotion_api_call, args=(chat_history,), daemon=True).start()

    def _emotion_api_call(self, chat_history):
        try:
            client = OpenAI(
                api_key='sk-72dc44468b874146ae058c087e287da0',
                base_url='https://api.deepseek.com' 
            )
            
            # 截取最后的 1500 个字符进行近期情绪分析
            history_to_send = chat_history[-1500:]
            
            prompt = (
                "You are an NLP sentiment analysis expert. Analyze the mood of the following chat history.\n"
                "Respond in English only.\n"
                "Please include:\n"
                "1. Polarity: Positive, Negative, or Neutral.\n"
                "2. Core Emotion: 1-2 main emotions with one matching emoji.\n"
                "3. Reason: one short sentence explaining the mood.\n"
                "Use this format:\n"
                "Polarity: ...\n"
                "Core Emotion: ...\n"
                "Reason: ...\n\n"
                f"Chat history:\n\n{history_to_send}"
            )
            
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}]
            )
            
            result_text = response.choices[0].message.content
            
            # ⚠️ 使用安全的线程更新方式，防止 Mac 崩溃
            def safe_update():
                self.textCons.config(state=NORMAL)
                self.textCons.insert(END, f"\n========== 💖 NLP Sentiment / Mood ==========\n{result_text}\n==============================================\n\n")
                self.textCons.config(state=DISABLED)
                self.textCons.see(END)
            
            self.Window.after(0, safe_update)
            
        except Exception as e:
            error_msg = f"NLP sentiment analysis failed: {e}"
            self.Window.after(0, lambda: self._show_system_msg(error_msg))

    def sendButton(self, msg):
        """用户点击 Send 按钮时触发，只负责把消息交给后台线程，不直接调状态机"""
        self.textCons.config(state=DISABLED)
        self.my_msg = msg
        self.entryMsg.delete(0, END)
        # 处理 AI 图片命令
        if msg.startswith("/aipic:"):
            prompt = msg[len("/aipic:"):].strip()
            if prompt:
                self._show_system_msg(f"正在为您生成图片：'{prompt}'...")
                threading.Thread(target=self.generate_ai_image,
                                 args=(prompt,), daemon=True).start()
                self.my_msg = ""   # 清空，防止后台线程把它当普通文字
                return
        # 普通消息：my_msg 已被赋值，proc 线程会检测到并处理
    
    def generate_ai_image(self, prompt):
        import urllib.parse
        import random
        encoded_prompt = urllib.parse.quote(prompt)
        seed = random.randint(1, 100000)
        img_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=512&height=512"
        try:
            self.display_image(f"{self.name}(AI)", img_url)
            image_packet = json.dumps({
                "action": "exchange",
                "from": self.name,
                "message": f"[AI图片: {prompt}]",
                "image_url": img_url,
                "is_image": True
            })
            self.send(image_packet)
        except Exception as e:
            print("AI图片生成失败:", e)
            self._show_system_msg(f"生成失败: {e}")

    def display_image(self, sender, img_url):
        def task():
            try:
                r = requests.get(img_url, timeout=90)
                r.raise_for_status()
                image_raw = Image.open(io.BytesIO(r.content))
                image_raw.thumbnail((250, 250))
                photo = ImageTk.PhotoImage(image_raw)
                self.Window.after(0, lambda: self._insert_image_to_text(sender, photo))
            except Exception as e:
                self._show_system_msg(f"图片下载失败: {str(e)}")
        threading.Thread(target=task, daemon=True).start()

    def _insert_image_to_text(self, sender, photo):
        self.image_cache.append(photo)
        self.textCons.config(state=NORMAL)
        self.textCons.insert(END, f"{sender}: \n")
        self.textCons.image_create(END, image=photo)
        self.textCons.insert(END, "\n\n")
        self.textCons.config(state=DISABLED)
        self.textCons.see(END)

    def _show_system_msg(self, text):
        self.textCons.config(state=NORMAL)
        self.textCons.insert(END, f"System: {text}\n\n")
        self.textCons.config(state=DISABLED)
        self.textCons.see(END)

    def safe_update_ui(self, func):
        self.Window.after(0, func)

    def proc(self):
        """后台线程：统一处理接收和发送，并更新界面"""
        while True:
            try:
                read, write, error = select.select([self.socket], [], [], 0.1)
                peer_msg = ""
                # 1. 检查是否有新消息到达
                if self.socket in read:
                    peer_msg = self.recv()
                    if not peer_msg:     
                        self.safe_update_ui(lambda: (     # 连接断开
                        self.textCons.config(state=NORMAL),
                        self.textCons.insert(END, "\n[系统] 与服务器断开连接\n"),
                        self.textCons.config(state=DISABLED)
                        ))
                        break
                    try:
                        msg_data = json.loads(peer_msg)
                    except:
                        # 非 JSON 消息直接忽略
                        pass
                    else:
                        # 2. 处理特殊消息类型
                        if msg_data.get("is_image"):
                            self.display_image(msg_data["from"], msg_data["image_url"])
                            continue
                        if msg_data.get("action", "").startswith("game_"):
                            self.Window.after(0, lambda data=msg_data: self.handle_game_message(data))
                            continue
                # 3. 交给状态机处理（我的消息 + 对方的消息）
                if len(self.my_msg) > 0 or len(peer_msg) > 0:
                    output = self.sm.proc(self.my_msg, peer_msg)
                    self.my_msg = ""          # 处理完立即清空

                    # 4. 将状态机返回的文本显示到界面
                    if output and output.strip():
                        def safe_update(text=output):
                            self.textCons.config(state=NORMAL)
                            self.textCons.insert(END, text + "\n\n")
                            self.textCons.config(state=DISABLED)
                            self.textCons.see(END)
                        self.Window.after(0, safe_update)
               

            except Exception as e:
                print("proc error:", e)
                # 防止线程因意外退出，可以加短暂 sleep 后 continue
                continue

    def invite_game(self):
        from tkinter import simpledialog
        opponent = simpledialog.askstring("邀请游戏", "输入对方用户名:")
        if opponent and opponent.strip():
            self.send(json.dumps({"action": "game_invite", "target": opponent.strip()}))

    def run(self):
        self.login()

    def handle_game_message(self, msg):
        action = msg.get("action")
        if action == "game_invite":
            from_name = msg["from"]
            from tkinter import messagebox
            if messagebox.askyesno("游戏邀请", f"{from_name} 邀请你玩井字棋，接受吗？"):
                self.send(json.dumps({"action": "game_accept", "from": from_name}))
            else:
                self.send(json.dumps({"action": "game_decline", "from": from_name}))
        elif action == "game_start":
            from tictactoe_game import TicTacToeGame
            game_id = msg["game_id"]
            opponent = msg["opponent"]
            my_name = msg["you"]
            turn = msg["turn"]
            my_mark = msg["my_mark"]   # 服务器已告知我是 X 还是 O
            self.current_game = TicTacToeGame(my_name, opponent, game_id, my_mark, self.send)
            self.current_game.set_turn(turn == my_name)
        elif action == "game_move":
            if self.current_game:
                row, col = msg["move"]
                mark = msg.get("mark", "X")
                self.current_game.update_move(row, col, mark)
                turn = msg["turn"]
                self.current_game.set_turn(turn == self.current_game.my_name)
        elif action == "game_over":
            if self.current_game:
                self.current_game.game_over(msg["winner"])
                self.current_game = None
        elif action == "game_decline":
            from tkinter import messagebox
            messagebox.showinfo("游戏邀请", f"{msg['from']} 拒绝了你的邀请")
        elif action == "game_error":
            from tkinter import messagebox
            messagebox.showerror("游戏错误", msg["msg"])

if __name__ == "__main__":
    g = GUI()

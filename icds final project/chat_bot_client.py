# chat_bot_client.py
import json
import socket
import argparse
from chat_utils import SERVER, CHAT_PORT, mysend, myrecv
from chat_client_class import Client
from openai import OpenAI

class BotClient(Client):
    def __init__(self, args, bot_name="ChatBot"):
        super().__init__(args)
        self.bot_name = bot_name
        self.running = True

    def init_chat(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        svr = SERVER if self.args.d is None else (self.args.d, CHAT_PORT)
        self.socket.connect(svr)

    def get_response(self, user_message):
        if not hasattr(self, 'client') or self.client is None:
            try:
                self.client = OpenAI(
                    api_key='sk-72dc44468b874146ae058c087e287da0',
                    # 【修复点1】Deepseek 的 base_url 是下面的地址，没有 v4
                    base_url='https://api.deepseek.com' 
                )
                print("[Bot] OpenAI 客户端初始化成功")
            except Exception as e:
                print(f"[Bot] OpenAI 初始化失败: {e}")
                self.client = None

        system_prompt = "你是一个乐于助人的中文聊天助手，你的名字叫ChatBot，请用友好、热情的语气回答问题。"
        self.conversation_history = [
                {"role": "system", "content": system_prompt}
        ]

        self.conversation_history.append({"role": "user", "content": user_message})
        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat", 
                messages=self.conversation_history
            )
            reply = response.choices[0].message.content
        except Exception as e:
            print(f"调用 OpenAI API 时出错: {e}")
            reply = "抱歉，我暂时无法思考，请稍后再试。"

        return reply
    
    def run_bot(self):
        self.init_chat()
        
        # ========== 【修复点2】只在这里保留唯一一次登录逻辑 ==========
        login_msg = json.dumps({"action": "login", "name": self.bot_name})
        mysend(self.socket, login_msg)
        login_response = json.loads(myrecv(self.socket))
        
        if login_response.get("status") != "ok":
            print(f"❌ 机器人 {self.bot_name} 登录失败！(可能是名字冲突)")
            self.quit()
            return
            
        print(f"🎉 机器人 {self.bot_name} 登录成功，正在待命！")
        # ============================================================
        
        # 告知服务器我是机器人 (用 try 包裹防止服务器不支持这个指令)
        try:
            mysend(self.socket, json.dumps({"action": "i_am_bot"}))
        except:
            pass
            
        # 设置超时
        self.socket.settimeout(1.0)
        # 主循环
        while self.running:
            try:
                raw_msg = myrecv(self.socket)
                if raw_msg:
                    self.process_message(raw_msg)
            except socket.timeout:
                continue
            except Exception as e:
                print(f"机器人运行出错: {e}")
                break
        self.quit()

    def process_message(self, raw_msg):
        try:
            msg_data = json.loads(raw_msg)
        except json.JSONDecodeError:
            return
            
        if msg_data.get("action") == "connect" and msg_data.get("status") == "request":
            sender = msg_data.get("from", "Someone")
            welcome_msg = f"@{sender} 你好！我是机器人 {self.bot_name}，有什么可以帮你的？"
            reply_packet = json.dumps({
                "action": "exchange",
                "from": f"[{self.bot_name}]",
                "message": welcome_msg
            })
            mysend(self.socket, reply_packet)
            return
            
        # 只处理 exchange 消息，且不是自己发出的
        if msg_data.get("action") == "exchange" and msg_data.get("from") != f"[{self.bot_name}]":
            full_message = msg_data.get("message", "")
            sender_raw = msg_data.get("from", "Someone")
            sender = sender_raw.strip('[]')   # 去掉方括号
            
            # 【修复点3】去掉了强制需要 @ 的限制，直接获取你想说的话
            user_question = full_message.replace(f"@{self.bot_name}", "").strip()
            if not user_question:
                user_question = "你好"
                
            reply_content = self.get_response(user_question)
            reply_msg = f"@{sender} {reply_content}"
            
            reply_packet = json.dumps({
                "action": "exchange",
                "from": f"[{self.bot_name}]",
                "message": reply_msg
            })
            mysend(self.socket, reply_packet)

def main():
    parser = argparse.ArgumentParser(description='Chat Bot Client')
    parser.add_argument('-d', type=str, default=None, help='server IP addr')
    # 【修复点4】将默认的 SmartBot 改为了 ChatBot
    parser.add_argument('-n', '--name', type=str, default='ChatBot', help='bot name')
    args = parser.parse_args()
    bot = BotClient(args, bot_name=args.name)
    bot.run_bot()

if __name__ == "__main__":
    main()
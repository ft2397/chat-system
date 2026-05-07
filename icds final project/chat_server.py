"""
Created on Tue Jul 22 00:47:05 2014

@author: alina, zzhang
"""

import time
import socket
import select
import sys
import string
import indexer
import json
import pickle as pkl
from chat_utils import *
import chat_group as grp

class Server:
    def __init__(self):
        self.new_clients = [] #list of new sockets of which the user id is not known
        self.logged_name2sock = {} #dictionary mapping username to socket
        # 在 __init__ 方法中找到类似 self.logged_name2sock = {} 的位置，添加下面这行
        self.bot_names = set()  # 用于存储机器人的名字
        self.games = {}          # game_id -> 游戏信息
        self.next_game_id = 1
        self.logged_sock2name = {} # dict mapping socket to user name
        self.all_sockets = []
        self.group = grp.Group()
        #start server
        self.server=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.bind(SERVER)
        self.server.listen(5)
        self.all_sockets.append(self.server)
        #initialize past chat indices
        self.indices={}
        # sonnet
        # self.sonnet_f = open('AllSonnets.txt.idx', 'rb')
        # self.sonnet = pkl.load(self.sonnet_f)
        # self.sonnet_f.close()
        self.sonnet = indexer.PIndex("AllSonnets.txt")
        
    def new_client(self, sock):
        #add to all sockets and to new clients
        print('new client...')
        sock.setblocking(0)
        self.new_clients.append(sock)
        self.all_sockets.append(sock)

    def login(self, sock):
        try:
            msg = json.loads(myrecv(sock))
            print("login:", msg)
            if msg.get("action") == "login":
                name = msg["name"]
                if not self.group.is_member(name):
                    self.new_clients.remove(sock)
                    self.logged_name2sock[name] = sock
                    self.logged_sock2name[sock] = name
                    if name not in self.indices:
                        try:
                            self.indices[name] = pkl.load(open(name+'.idx','rb'))
                        except IOError:
                            self.indices[name] = indexer.Index(name)
                    print(name + ' logged in')
                    self.group.join(name)
                    # 发送登录成功
                    mysend(sock, json.dumps({"action":"login", "status":"ok"}))

                    # 等待客户端告知是否为机器人（短超时）
                    sock.settimeout(1.0)
                    try:
                        post_msg = json.loads(myrecv(sock))
                        if post_msg.get("action") == "i_am_bot":
                            self.bot_names.add(name)
                            print(f"识别到机器人 {name}")
                    except:
                        pass  # 不是机器人或超时
                    finally:
                        sock.settimeout(None)
                else:
                    mysend(sock, json.dumps({"action":"login", "status":"duplicate"}))
                    print(name + ' duplicate login attempt')
            else:
                print('wrong code received')
                self.all_sockets.remove(sock)
                sock.close()
        except Exception as e:
            print(f"login error: {e}")
            if sock in self.all_sockets:
                self.all_sockets.remove(sock)
            sock.close()
        
    def logout(self, sock):
        #remove sock from all lists
        name = self.logged_sock2name[sock]
        pkl.dump(self.indices[name], open(name + '.idx','wb'))
        del self.indices[name]
        del self.logged_name2sock[name]
        del self.logged_sock2name[sock]
        self.all_sockets.remove(sock)
        self.group.leave(name)
        sock.close()

#==============================================================================
# main command switchboard
#==============================================================================
    def handle_msg(self, from_sock):
        #read msg code
        msg = myrecv(from_sock)
        if len(msg) > 0:
#==============================================================================
# handle connect request
#==============================================================================
            msg = json.loads(msg)
            if msg["action"] == "connect":
                to_name = msg["target"]
                from_name = self.logged_sock2name[from_sock]
                if to_name == from_name:
                    msg = json.dumps({"action":"connect", "status":"self"})
                # connect to the peer
                elif self.group.is_member(to_name):
                    to_sock = self.logged_name2sock[to_name]
                    self.group.connect(from_name, to_name)
                    the_guys = self.group.list_me(from_name)
                    msg = json.dumps({"action":"connect", "status":"success"})
                    for g in the_guys[1:]:
                        to_sock = self.logged_name2sock[g]
                        mysend(to_sock, json.dumps({"action":"connect", "status":"request", "from":from_name}))
                else:
                    msg = json.dumps({"action":"connect", "status":"no-user"})
                mysend(from_sock, msg)
#==============================================================================
# handle messeage exchange: one peer for now. will need multicast later
#==============================================================================
            elif msg["action"] == "exchange":
                from_name = self.logged_sock2name[from_sock]
                if from_name in self.bot_names and f"@{from_name}" in msg["message"]:
                    return
                the_guys = self.group.list_me(from_name)
                #said = msg["from"]+msg["message"]
                said2 = text_proc(msg["message"], from_name)
                self.indices[from_name].add_msg_and_index(said2)
                payload = {
                    "action": "exchange",
                    "from": msg["from"],
                    "message": msg["message"]
                }
                if "is_image" in msg:
                    payload["is_image"] = msg["is_image"]
                if "image_url" in msg:
                    payload["image_url"] = msg["image_url"]

                for g in the_guys[1:]:
                    to_sock = self.logged_name2sock[g]
                    self.indices[g].add_msg_and_index(said2)
                    mysend(to_sock, json.dumps(payload))
#==============================================================================
#                 listing available peers
#==============================================================================
            elif msg["action"] == "list":
                from_name = self.logged_sock2name[from_sock]
                msg = self.group.list_all()
                mysend(from_sock, json.dumps({"action":"list", "results":msg}))
#==============================================================================
#             retrieve a sonnet
#==============================================================================
            elif msg["action"] == "poem":
                poem_indx = int(msg["target"])
                from_name = self.logged_sock2name[from_sock]
                print(from_name + ' asks for ', poem_indx)
                poem = self.sonnet.get_poem(poem_indx)
                poem = '\n'.join(poem).strip()
                print('here:\n', poem)
                mysend(from_sock, json.dumps({"action":"poem", "results":poem}))
#==============================================================================
#                 time
#==============================================================================
            elif msg["action"] == "time":
                ctime = time.strftime('%d.%m.%y,%H:%M', time.localtime())
                mysend(from_sock, json.dumps({"action":"time", "results":ctime}))
#==============================================================================
#                 search
#==============================================================================
            elif msg["action"] == "search":
                term = msg["target"]
                from_name = self.logged_sock2name[from_sock]
                print('search for ' + from_name + ' for ' + term)
                # search_rslt = (self.indices[from_name].search(term))
                search_rslt = '\n'.join([x[-1] for x in self.indices[from_name].search(term)])
                print('server side search: ' + search_rslt)
                mysend(from_sock, json.dumps({"action":"search", "results":search_rslt}))
#==============================================================================
# game invitation
#==============================================================================    
            elif msg["action"] == "game_invite":
                from_name = self.logged_sock2name[from_sock]
                to_name = msg["target"]
                if to_name in self.logged_name2sock:
                    to_sock = self.logged_name2sock[to_name]
                    mysend(to_sock, json.dumps({"action": "game_invite", "from": from_name}))
                    mysend(from_sock, json.dumps({"action": "game_invite", "status": "sent", "to": to_name}))
                else:
                    mysend(from_sock, json.dumps({"action": "game_invite", "status": "offline"}))
#==============================================================================
# accept invitation
#==============================================================================
            elif msg["action"] == "game_accept":
                from_name = self.logged_sock2name[from_sock]   # 接受者
                inviter = msg["from"]                           # 邀请者
                if inviter in self.logged_name2sock:
                    game_id = self.next_game_id
                    self.next_game_id += 1
                    # 邀请者为 X，接受者为 O
                    self.games[game_id] = {
                        "player1": inviter,
                        "player2": from_name,
                        "board": [["" for _ in range(3)] for _ in range(3)],
                        "turn": inviter,
                        "status": "active"
                    }
        # 通知双方游戏开始
                    for p in [inviter, from_name]:
                        sock = self.logged_name2sock[p]
                        my_mark = "X" if p == inviter else "O"
                        mysend(sock, json.dumps({
                            "action": "game_start",
                            "game_id": game_id,
                            "you": p,
                            "opponent": inviter if p == from_name else from_name,
                            "turn": inviter,   # 邀请者先手
                            "inviter": inviter,       # 新增
                            "my_mark": my_mark
                        }))
                else:
                    mysend(from_sock, json.dumps({"action": "game_error", "msg": "邀请者已离线"}))
#==============================================================================
# refuse invitation
#==============================================================================
            elif msg["action"] == "game_decline":
                from_name = self.logged_sock2name[from_sock]
                inviter = msg["from"]
                if inviter in self.logged_name2sock:
                    mysend(self.logged_name2sock[inviter], json.dumps({"action": "game_decline", "from": from_name}))
#==============================================================================
# play
#==============================================================================
            elif msg["action"] == "game_move":
                from_name = self.logged_sock2name[from_sock]
                game_id = msg["game_id"]
                if game_id not in self.games:
                    return
                game = self.games[game_id]
                row, col = msg["move"]
                mark = "X" if game["player1"] == from_name else "O"
                game["board"][row][col] = mark
                # 检查胜负
                winner = self.check_winner(game["board"])
                draw = self.is_draw(game["board"])
                if winner or draw:
                    game["status"] = "finished"
                    result_mark = winner if winner else "draw"
                    for p in [game["player1"], game["player2"]]:
                        sock = self.logged_name2sock[p]
                        mysend(sock, json.dumps({"action":"game_move","move":[row,col],"mark":mark,"game_id":game_id}))
                        mysend(sock, json.dumps({"action": "game_over", "winner": result_mark, "game_id": game_id}))
                    del self.games[game_id]
                    return
                else:
                    # 切换回合
                    game["turn"] = game["player2"] if game["turn"] == game["player1"] else game["player1"]
                    # 广播移动和新的回合
                    for p in [game["player1"], game["player2"]]:
                        sock = self.logged_name2sock[p]
                        mysend(sock, json.dumps({
                            "action": "game_move","from":from_name,"move":[row, col],
                            "mark":mark,"game_id": game_id,
                            "turn": game["turn"]
                        }))
#==============================================================================
# the "from" guy has had enough (talking to "to")!
#==============================================================================
            elif msg["action"] == "disconnect":
                from_name = self.logged_sock2name[from_sock]
                the_guys = self.group.list_me(from_name)
                self.group.disconnect(from_name)
                the_guys.remove(from_name)
                if len(the_guys) == 1:  # only one left
                    g = the_guys.pop()
                    to_sock = self.logged_name2sock[g]
                    mysend(to_sock, json.dumps({"action":"disconnect"}))
#==============================================================================
#                 the "from" guy really, really has had enough
#==============================================================================

        else:
            #client died unexpectedly
            self.logout(from_sock)

#==============================================================================
# main loop, loops *forever*
#==============================================================================
    def run(self):
        print ('starting server...')
        while(1):
           read,write,error=select.select(self.all_sockets,[],[])
           print('checking logged clients..')
           for logc in list(self.logged_name2sock.values()):
               if logc in read:
                   self.handle_msg(logc)
           print('checking new clients..')
           for newc in self.new_clients[:]:
               if newc in read:
                   self.login(newc)
           print('checking for new connections..')
           if self.server in read :
               #new client request
               sock, address=self.server.accept()
               self.new_client(sock)
#==============================================================================
# check winner
#==============================================================================
    def check_winner(self,board):
        for i in range(3):
            if board[i][0] and board[i][0] == board[i][1] == board[i][2]:
                return board[i][0]
            if board[0][i] and board[0][i] == board[1][i] == board[2][i]:
                return board[0][i]
        if board[0][0] and board[0][0] == board[1][1] == board[2][2]:
            return board[0][0]
        if board[0][2] and board[0][2] == board[1][1] == board[2][0]:
            return board[0][2]
        return None
    def is_draw(self,board):
        for row in board:
            if any(cell == "" for cell in row):
                return False
        return True
        
def main():
    server=Server()
    server.run()

main()

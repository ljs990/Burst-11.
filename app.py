from flask import Flask, render_template, request, session
from flask_socketio import SocketIO, emit, join_room
import random

app = Flask(__name__)
app.secret_key = "burst11_secret_key_for_school_project"
socketio = SocketIO(app, cors_allowed_origins="*")

# 게임 데이터 저장소 (메모리)
games = {
    "room1": {
        "players": {}, # {session_id: {"name": name, "hand": []}}
        "deck": [],
        "last_card": None,
        "is_started": False
    }
}

def create_deck():
    colors = ['red', 'blue', 'green', 'yellow']
    # 1부터 12까지 숫자 카드 생성 (총 48장)
    deck = [{'color': c, 'number': n} for c in colors for n in range(1, 13)]
    random.shuffle(deck)
    return deck

@app.route('/')
def index():
    return render_template('index.html')

# --- 실시간 통신 로직 ---

@socketio.on('join')
def on_join(data):
    name = data.get('name', '익명')
    room = "room1"
    join_room(room)
    
    # 신규 플레이어 등록
    if request.sid not in games[room]['players']:
        games[room]['players'][request.sid] = {"name": name, "hand": []}
    
    emit('system_msg', {'msg': f'{name}님이 입장했습니다.'}, room=room)

@socketio.on('start_game')
def start_game():
    room = "room1"
    g = games[room]
    
    if len(g['players']) < 1:
        emit('system_msg', {'msg': '플레이어가 부족합니다.'})
        return

    g['deck'] = create_deck()
    g['is_started'] = True
    
    # 각 플레이어에게 카드 5장씩 배분
    for sid in g['players']:
        g['players'][sid]['hand'] = [g['deck'].pop() for _ in range(5)]
        socketio.emit('update_hand', {'hand': g['players'][sid]['hand']}, to=sid)
    
    # 시작 카드 설정
    g['last_card'] = g['deck'].pop()
    socketio.emit('game_ready', {'last_card': g['last_card']}, room=room)

@socketio.on('play_card')
def handle_play(data):
    sid = request.sid
    room = "room1"
    g = games[room]
    
    played_card = data['card']
    last_card = g['last_card']
    
    # [보안 판정] 색상 일치 OR 배수 관계 OR 약수 관계
    is_valid = (played_card['color'] == last_card['color'] or 
                played_card['number'] % last_card['number'] == 0 or 
                last_card['number'] % played_card['number'] == 0)
    
    if is_valid:
        # 서버에서 카드 제거 (클라이언트 변조 방지)
        player_hand = g['players'][sid]['hand']
        new_hand = [c for c in player_hand if not (c['color'] == played_card['color'] and c['number'] == played_card['number'])]
        g['players'][sid]['hand'] = new_hand
        g['last_card'] = played_card
        
        # 승리 확인
        if len(new_hand) == 0:
            emit('game_over', {'winner': g['players'][sid]['name']}, room=room)
        else:
            emit('update_board', {'last_card': g['last_card']}, room=room)
            emit('update_hand', {'hand': new_hand}, to=sid)
    else:
        emit('system_msg', {'msg': '규칙에 맞지 않는 카드입니다!'}, to=sid)

@socketio.on('draw_card')
def handle_draw():
    sid = request.sid
    room = "room1"
    g = games[room]
    
    if g['deck']:
        new_card = g['deck'].pop()
        g['players'][sid]['hand'].append(new_card)
        
        # 11장 이상이면 즉시 탈락(Burst)
        if len(g['players'][sid]['hand']) > 10:
            emit('burst', {'msg': '11장 초과! 패배했습니다.'}, to=sid)
            # 다른 사람들에게 알림
            emit('system_msg', {'msg': f"{g['players'][sid]['name']}님이 카드가 폭발해 탈락했습니다!"}, room=room)
        
        emit('update_hand', {'hand': g['players'][sid]['hand']}, to=sid)

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)


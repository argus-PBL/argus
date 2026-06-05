from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector

app = Flask(__name__)
CORS(app) # 프론트엔드(HTML)가 내 서버로 데이터를 보낼 수 있게 해줍니다.

# MySQL 데이터베이스 연결 함수
def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",        # 본인의 MySQL 아이디
        password="비밀번호", # 본인의 MySQL 비밀번호
        database="argus_db"
    )

# 프론트엔드에서 데이터를 받는 통로 (API)
@app.route('/api/log', methods=['POST'])
def save_log():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    # 받은 데이터를 DB에 저장
    sql = "INSERT INTO traffic_logs (target_id, action) VALUES (%s, %s)"
    cursor.execute(sql, (data['target_id'], data['action']))
    conn.commit()
    return jsonify({"status": "success"}), 200

if __name__ == '__main__':
    app.run(debug=True, port=5000)

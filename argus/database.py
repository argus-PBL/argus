#Neo4j 연결 및 쿼리 실행 전용 모듈
from neo4j import GraphDatabase
import streamlit as st

URI = "bolt://localhost:7687"
AUTH = ("neo4j", "1234")

class Neo4jConnector:
    def __init__(self, uri, auth):
        self.driver = GraphDatabase.driver(uri, auth=auth)

    def fetch_dashboard_data(self):
        """Neo4j에서 보안 위협 노드 데이터를 조회하여 리스트 변수로 반환"""
        query = """
        MATCH (h:HOST)-[:SPAWNED]->(p:PROCESS)-[:WROTE]->(f:FILE)
        RETURN h.name AS host_name, p.name AS process_name, f.name AS file_name
        """
        results = []
        try:
            with self.driver.session() as session:
                records = session.run(query)
                for record in records:
                    # 파이썬 딕셔너리 변수에 차곡차곡 담기
                    results.append({
                        "host": record["host_name"],
                        "process": record["process_name"],
                        "file": record["file_name"]
                    })
        except Exception as e:
            st.error(f"데이터베이스 조회 오류: {e}")
        return results

@st.cache_resource
def get_db():
    return Neo4jConnector(URI, AUTH)
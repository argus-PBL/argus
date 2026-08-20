import sqlite3
import streamlit as st
from neo4j import GraphDatabase

def get_neo4j_driver():
    try:
        uri = st.secrets["neo4j"]["uri"]
        user = st.secrets["neo4j"]["user"]
        password = st.secrets["neo4j"]["password"]
        return GraphDatabase.driver(uri, auth=(user, password))
    except Exception as e:
        print(f"Neo4j 드라이버 초기화 오류: {e}")
        return None

def get_sqlite_connection():
    try:
        conn = sqlite3.connect("local.db")
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"SQLite 연결 오류: {e}")
        return None

@st.cache_data(ttl=10)
def get_all_scenario_ids():
    driver = get_neo4j_driver()
    if not driver:
        return []
    
    try:
        with driver:
            with driver.session() as session:
                # 엣지뿐만 아니라 노드 속성까지 통틀어서 scenario_id를 확실하게 다 끌어오도록 수정
                query = """
                MATCH (n)
                WHERE n.scenario_id IS NOT NULL
                RETURN DISTINCT n.scenario_id AS scenario_id
                UNION
                MATCH ()-[r]->()
                WHERE r.scenario_id IS NOT NULL
                RETURN DISTINCT r.scenario_id AS scenario_id
                """
                result = session.run(query)
                # 정수, 문자열 혼재 대응 및 정렬
                scenario_ids = sorted(list(set(str(record["scenario_id"]) for record in result if record["scenario_id"] is not None)))
                return scenario_ids
    except Exception as e:
        print(f"시나리오 ID 목록 조회 에러: {e}")
        return []

@st.cache_data(ttl=10)
def fetch_neo4j_graph(scenario_id):
    driver = get_neo4j_driver()
    if not driver:
        print("🔴 Neo4j 드라이버 연결 실패")
        return {"nodes": [], "edges": []}
    
    print(f"🔍 조회 시도하는 scenario_id: {scenario_id} (타입: {type(scenario_id)})")
    
    nodes_map = {}
    edges_list = []
    
    sqlite_conn = None
    try:
        sqlite_conn = get_sqlite_connection()
        
        with driver:
            with driver.session() as session:
                query = """
                MATCH (n)-[r]->(m)
                WHERE toString(r.scenario_id) = toString($scenario_id)
                RETURN n, r, m
                LIMIT 50
                """
                result = session.run(query, scenario_id=str(scenario_id))
                records = list(result)
                
                print(f"📊 조회된 쿼리 레코드 개수: {len(records)}")
                
                if not records:
                    return {"nodes": [], "edges": []}
                
                for record in records:
                    n, r, m = record["n"], record["r"], record["m"]
                    
                    def process_node(node):
                        node_id = str(node.element_id) if hasattr(node, 'element_id') else str(node.id)
                        if node_id not in nodes_map:
                            n_labels = list(node.labels)
                            n_label = n_labels[0] if n_labels else "Entity"
                            n_props = dict(node)
                            
                            node_name = (
                                n_props.get("name") or 
                                n_props.get("key") or 
                                n_props.get("filename") or 
                                n_props.get("path") or 
                                n_props.get("ip") or 
                                n_props.get("addr") or 
                                n_props.get("host") or 
                                n_props.get("process") or 
                                n_props.get("value") or
                                f"{n_label}_{node_id[-4:]}"
                            )
                            
                            is_ip = any(k in n_props for k in ["ip", "addr"]) or "." in str(node_name) and len(str(node_name).split('.')) == 4
                            node_color = "#ff4d4d" if is_ip else "#3388ff"
                            
                            nodes_map[node_id] = {
                                "data": {
                                    "id": node_id,
                                    "label": n_label,
                                    "name": str(node_name),
                                    "color": node_color
                                }
                            }
                        return node_id

                    n_id = process_node(n)
                    m_id = process_node(m)
                    
                    if r:
                        r_id = str(r.element_id) if hasattr(r, 'element_id') else str(r.id)
                        edges_list.append({
                            "data": {
                                "id": r_id,
                                "source": n_id,
                                "target": m_id,
                                "label": r.type
                            }
                        })
                
                return {
                    "nodes": list(nodes_map.values()),
                    "edges": edges_list
                }
                
    except Exception as e:
        print(f"데이터 렌더링 에러: {e}")
        return {"nodes": [], "edges": []}
        
    finally:
        # 에러가 나든 정상 종료되든 안전하게 SQLite 연결 해제
        if sqlite_conn:
            try:
                sqlite_conn.close()
            except:
                pass
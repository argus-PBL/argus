import sqlite3
import json
import os
import re
import streamlit as st
from neo4j import GraphDatabase

# 프로세스/바이너리 단위 인프라 노이즈 토큰
INFRA_STOPLIST_TOKENS = {
    "fluxbox", "Xvnc4", "dbus-daemon", "console-kit-daemon", "polkitd",
    "whoopsie", "rtkit-daemon", "NetworkManager", "/usr/bin/Xorg",
    "gnome-settings-daemon", "unity-panel-service",
    "/usr/lib/postgresql/9.1/bin/postgres", "/etc/cron.weekly",
    "/etc/ld.so.cache", "/sys/devices/system/cpu/online",
    "/etc/passwd", "/dev/urandom",
    "/usr/bin/pulseaudio",
}

GENERIC_TOPLEVEL_DIRS = {
    ",", "/etc", "/usr", "/var", "/var/log", "/root",
    "/root/Documents", "/tmp", "/dev", "/home", "/home/admin", "/usr/share",
}

def get_neo4j_driver():
    try:
        uri = st.secrets["neo4j"]["uri"]
        user = st.secrets["neo4j"]["user"]
        password = st.secrets["neo4j"]["password"]
        return GraphDatabase.driver(uri, auth=(user, password))
    except Exception as e:
        return None

def get_sqlite_connection():
    try:
        conn = sqlite3.connect("local.db")
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        return None

@st.cache_data(ttl=10)
def get_all_scenario_ids():
    driver = get_neo4j_driver()
    if not driver:
        return []
    try:
        with driver:
            with driver.session() as session:
                query = """
                MATCH ()-[r]->()
                WHERE r.scenario IS NOT NULL
                RETURN DISTINCT r.scenario AS scenario_val
                """
                result = session.run(query)
                return sorted(list(set(str(record["scenario_val"]) for record in result if record["scenario_val"] is not None)))
    except Exception as e:
        return []

UUID_PATTERN = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$|'
    r'^[0-9a-fA-F]{32}$'
)

def is_uuid(val):
    if not val:
        return False
    return bool(UUID_PATTERN.match(str(val).strip()))

def is_noise_node(node_name):
    if not node_name:
        return False
    name_str = str(node_name).strip()
    if name_str in INFRA_STOPLIST_TOKENS or name_str in GENERIC_TOPLEVEL_DIRS:
        return True
    return False

def identify_node_from_sqlite(sqlite_conn, node_uuid):
    if not sqlite_conn or not node_uuid:
        return None
    
    cur = sqlite_conn.cursor()
    
    # 1. file_objects
    cur.execute("SELECT * FROM file_objects WHERE uuid = ?", (node_uuid,))
    row = cur.fetchone()
    if row:
        return dict(row)
        
    # 2. netflow_objects
    cur.execute("SELECT * FROM netflow_objects WHERE uuid = ?", (node_uuid,))
    row = cur.fetchone()
    if row:
        return dict(row)
        
    # 3. principals
    cur.execute("SELECT * FROM principals WHERE uuid = ?", (node_uuid,))
    row = cur.fetchone()
    if row:
        return dict(row)
        
    # 4. subjects
    cur.execute("SELECT * FROM subjects WHERE uuid = ?", (node_uuid,))
    row = cur.fetchone()
    if row:
        return dict(row)
        
    return None

def generate_and_save_scenario_json(scenario_val):
    driver = get_neo4j_driver()
    if not driver:
        print("❌ Neo4j Driver 연결 실패")
        return False
    
    sqlite_conn = get_sqlite_connection()
    try:
        with driver:
            with driver.session() as session:
                query = """
                MATCH (n)-[r]->(m)
                WHERE toLower(toString(r.label)) = 'attack'
                  AND toString(r.scenario) = toString($scenario_val)
                RETURN n, r, m
                """
                result = session.run(query, scenario_val=str(scenario_val))
                records = list(result)
                
                print(f"🔍 [Debug] 시나리오 {scenario_val} 조회 건수: {len(records)}")
                
                if not records:
                    print(f"⚠️ [Warning] 조건에 일치하는 데이터가 없습니다.")
                    return False
                
                nodes_map = {}
                edges_list = []
                
                for record in records:
                    n, r, m = record["n"], record["r"], record["m"]
                    
                    def process_node(node):
                        raw_key = str(node.element_id) if hasattr(node, 'element_id') else str(node.id)
                        
                        if raw_key not in nodes_map:
                            n_props = dict(node)
                            node_uuid = n_props.get("uuid") or n_props.get("id") or raw_key
                            
                            # SQLite 추가 정보 조회 및 병합 (Neo4j 원본 우선)
                            db_props = identify_node_from_sqlite(sqlite_conn, node_uuid)
                            if db_props:
                                merged_props = {**db_props, **n_props}
                            else:
                                merged_props = n_props

                            # 노이즈 판별용 이름 추출
                            node_name = n_props.get("name") or n_props.get("filename") or n_props.get("path") or ""
                            noise_checked = is_uuid(node_name) or is_noise_node(node_name)
                            
                            # Neo4j 원본 프로퍼티 중심 구조로 매핑 (불필요한 라벨 필드 제거)
                            nodes_map[raw_key] = {
                                "uuid_check": noise_checked,
                                "data": {
                                    "id": raw_key,
                                    "properties": merged_props
                                }
                            }
                        return nodes_map[raw_key]

                    n_node_info = process_node(n)
                    m_node_info = process_node(m)
                    
                    if n_node_info["uuid_check"] or m_node_info["uuid_check"]:
                        continue
                        
                    n_id = n_node_info["data"]["id"]
                    m_id = m_node_info["data"]["id"]
                    
                    if r:
                        edge_id = str(r.element_id) if hasattr(r, 'element_id') else str(r.id)
                        r_props = dict(r)
                        
                        edges_list.append({
                            "data": {
                                "id": edge_id,
                                "source": n_id,
                                "target": m_id,
                                "label": r.type,
                                "properties": r_props
                            }
                        })
                
                filtered_nodes = [item["data"] for item in nodes_map.values() if not item["uuid_check"]]
                
                graph_data = {
                    "nodes": filtered_nodes,
                    "edges": edges_list
                }
                
                file_name = f"attack_scenario_{scenario_val}.json"
                with open(file_name, "w", encoding="utf-8") as f:
                    json.dump(graph_data, f, ensure_ascii=False, indent=2)
                
                return True
    except Exception as e:
        print(f"🔥 에러 발생: {e}")
        return False
    finally:
        if sqlite_conn:
            sqlite_conn.close()

@st.cache_data(ttl=10)
def fetch_neo4j_graph(scenario_val):
    file_name = f"attack_scenario_{scenario_val}.json"
    
    if not os.path.exists(file_name):
        success = generate_and_save_scenario_json(scenario_val)
        if not success:
            return {"nodes": [], "edges": []}
            
    try:
        with open(file_name, "r", encoding="utf-8") as f:
            graph_data = json.load(f)
            if isinstance(graph_data, dict) and "nodes" in graph_data:
                return graph_data
    except Exception:
        pass

    return {"nodes": [], "edges": []}
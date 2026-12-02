import streamlit as st
import requests
import time
import os

# 設定頁面配置
st.set_page_config(
    page_title="Speech-to-RAG Assistant",
    page_icon="🎙️",
    layout="wide"
)

# 後端 URL 設定：優先使用環境變數，預設 localhost:8002
BACKEND_URL = os.getenv("STREAMLIT_BACKEND_URL", "http://localhost:8002")

def wait_for_backend():
    """輪詢後端狀態，直到系統就緒"""
    holder = st.empty()
    seen_messages = set()

    while True:
        try:
            response = requests.get(f"{BACKEND_URL}/status", timeout=2)
            if response.status_code == 200:
                data = response.json()
                messages = data.get("messages", [])
                ready = data.get("ready", False)

                with holder.container():
                    for msg in messages:
                        if msg not in seen_messages:
                            st.markdown(msg)
                            seen_messages.add(msg)

                if ready:
                    # 稍微延遲讓使用者看到最後一條訊息
                    time.sleep(0.5)
                    holder.empty()
                    return True
            else:
                with holder.container():
                    st.info("等待後端服務回應...")
        except Exception:
            with holder.container():
                st.info("等待後端服務啟動中...")

        time.sleep(1)

def resolve_filename(raw_input):
    """
    檔名匹配邏輯：
    1. 若輸入含副檔名 (.wav, .mp3, .m4a) -> 直接精確比對
    2. 若不含副檔名 -> 依優先序 [wav, mp3, m4a] 嘗試匹配
    """
    raw = raw_input.strip()
    if not raw:
        return []

    ext = os.path.splitext(raw)[1].lower()
    if ext in (".wav", ".mp3", ".m4a"):
        return [raw]

    # 優先順位: wav -> mp3 -> m4a
    return [raw + ".wav", raw + ".mp3", raw + ".m4a"]

def fetch_status(filename):
    """查一次上傳狀態；查不到（404）或後端連不上時回傳 None"""
    try:
        res = requests.get(f"{BACKEND_URL}/speech/status/{filename}", timeout=2)
    except requests.RequestException:
        return None
    if res.status_code != 200:
        return None
    return res.json().get("status")


def source_label(src):
    """來源標題：檔名加上送進 LLM 的 chunk 範圍"""
    lo, hi = src.get("window") or (src["chunk"], src["chunk"])
    if lo == hi:
        return f"{src['filename']}（Chunk {lo}）"
    return f"{src['filename']}（Chunk {lo}–{hi}，命中 Chunk {src['chunk']}）"


def is_finished(status):
    """completed 或 failed: ... 都代表處理結束，不必再輪詢"""
    return status is not None and (status == "completed" or status.startswith("failed"))


@st.fragment(run_every=2)
def upload_progress():
    """上傳後每 2 秒自動查一次狀態，直到完成或失敗"""
    track = st.session_state.get("tracking")
    if not track:
        return
    if not track.get("done"):
        status = fetch_status(track["filename"])
        track["elapsed"] = time.time() - track["start"]
        if status is not None:
            track["status"] = status
        track["done"] = is_finished(status)
    msg = f"`{track['filename']}`：**{track.get('status', 'processing')}**（{track['elapsed']:.0f} 秒）"
    if track["done"] and track["status"] == "completed":
        st.success(msg)
    elif track["done"]:
        st.error(msg)
    else:
        st.info("處理中，每 2 秒自動更新　" + msg)


def main():
    # 初始化 Session State
    if "initialized" not in st.session_state:
        st.session_state.initialized = False
        st.session_state.last_query = None
        st.session_state.last_answer = None
        st.session_state.last_sources = None

    # 1. 啟動等待流程
    if not st.session_state.initialized:
        if wait_for_backend():
            st.session_state.initialized = True
            st.rerun()
        return

    # --- 正式功能頁面 ---
    st.title("🎙️ Speech-to-RAG Assistant")
    st.markdown("---")

    # 使用兩欄佈局
    col1, col2 = st.columns([1, 2], gap="large")

    with col1:
        st.subheader("📁 檔案管理")

        # A. 上傳音檔區塊
        with st.container(border=True):
            st.markdown("**上傳音檔**")
            uploaded_file = st.file_uploader(
                "選擇音訊檔 (.wav, .mp3, .m4a)",
                type=["wav", "mp3", "m4a"],
                key="file_uploader",
                help="每個檔案最大 600 MB，音檔最長 4.5 小時"
            )
            if st.button("開始上傳", use_container_width=True):
                if uploaded_file:
                    try:
                        # 準備檔案傳送
                        # 傳檔案物件，不用 getvalue() 再複製一份到記憶體
                        uploaded_file.seek(0)
                        files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
                        start = time.time()
                        res = requests.post(f"{BACKEND_URL}/speech/upload", files=files)
                        if res.status_code == 201:
                            data = res.json()
                            st.success(f"上傳成功！檔名: {data['filename']}")
                            if data.get("status") == "processing":
                                st.session_state.tracking = {"filename": data["filename"], "start": start}
                            else:
                                st.session_state.tracking = None
                                st.info(data.get("status", ""))
                        else:
                            st.error(f"上傳失敗: {res.text}")
                    except Exception as e:
                        st.error(f"連線錯誤: {e}")
                else:
                    st.warning("請先選擇檔案")

            upload_progress()

        st.markdown("<br>", unsafe_allow_html=True)

        # B. 調閱音檔狀態區塊
        with st.container(border=True):
            st.markdown("**調閱上傳狀態**")
            # 使用 key 以便內容在 Enter 後保留
            status_query = st.text_input("輸入檔名 (可不含副檔名)", key="status_input")

            if status_query:
                # 當使用者按下 Enter 時，這裡會觸發 (Streamlit 機制)
                candidates = resolve_filename(status_query)
                found = False
                for cand in candidates:
                    try:
                        res = requests.get(f"{BACKEND_URL}/speech/status/{cand}")
                        if res.status_code == 200:
                            data = res.json()
                            st.success(f"檔案: `{data['filename']}`\n狀態: **{data['status']}**")
                            found = True
                            break
                    except Exception:
                        continue
                if not found:
                    st.error(f"找不到檔名為 `{status_query}` 的相關紀錄")

    with col2:
        st.subheader("💬 RAG 語意問答")

        # C. 問 RAG 系統問題區塊
        with st.container(border=True):
            # 輸入框：按 Enter 送出，內容保留
            question = st.text_input("請輸入您想詢問的問題", key="question_input")

            # 偵測是否為新問題送出 (避免 rerun 時重複呼叫 API)
            if question and question != st.session_state.get("last_query"):
                with st.spinner("思考中..."):
                    try:
                        res = requests.post(
                            f"{BACKEND_URL}/rag/ask",
                            json={"question": question}
                        )
                        if res.status_code == 200:
                            data = res.json()
                            st.session_state.last_query = question
                            st.session_state.last_answer = data.get("answer")
                            st.session_state.last_sources = data.get("sources", [])
                        else:
                            st.error(f"後端錯誤: {res.text}")
                    except Exception as e:
                        st.error(f"連線失敗: {e}")

        st.markdown("<br>", unsafe_allow_html=True)

        # D. 回答生成區域
        if st.session_state.last_answer:
            with st.container(border=True):
                st.markdown("**Answer**")
                st.markdown(st.session_state.last_answer)

                if st.session_state.last_sources:
                    st.markdown("---")
                    st.markdown(f"**🔍 送進 LLM 的段落（{len(st.session_state.last_sources)} 段）**")
                    for i, src in enumerate(st.session_state.last_sources, 1):
                        with st.expander(f"{i}. {source_label(src)}"):
                            st.text(src.get("text", ""))

if __name__ == "__main__":
    main()

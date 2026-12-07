import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

st.set_page_config(page_title="YouTube Video Summarizer", page_icon="🎬")
st.title("🎬 YouTube Video Summarizer")

# ---------- Configuration (sidebar) ----------
st.sidebar.header("⚙️ Configuration")
api_key = st.sidebar.text_input("Enter your Groq API key", type="password")


@st.cache_data
def get_models(key):
    all_models = Groq(api_key=key).models.list().data
    skip = ["whisper", "tts", "orpheus", "guard"]
    return sorted(m.id for m in all_models if not any(word in m.id for word in skip))


models = []
if api_key:
    try:
        models = get_models(api_key)
    except Exception:
        st.sidebar.error("Could not load models. Check your API key.")
default = models.index("openai/gpt-oss-20b") if "openai/gpt-oss-20b" in models else 0
model = st.sidebar.selectbox("Model", models, index=default)
st.sidebar.markdown("Get a free key at [console.groq.com/keys](https://console.groq.com/keys)")


# ---------- Helper functions ----------
def get_video_id(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


def get_transcript(video_id):
    transcript = YouTubeTranscriptApi().fetch(video_id, languages=["en", "hi", "ur"])
    return " ".join(snippet.text for snippet in transcript)


def ask_groq(messages):
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(model=model, messages=messages)
    return response.choices[0].message.content


# ---------- Memory between clicks ----------
if "summary" not in st.session_state:
    st.session_state.transcript = ""
    st.session_state.summary = ""
    st.session_state.chat = []

# ---------- Input + Summarize ----------
url = st.text_input("Paste a YouTube link")
pasted = st.text_area("...or paste a transcript here", height=150)

if st.button("Summarize"):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
        st.stop()
    try:
        if pasted.strip():
            text = pasted
        else:
            video_id = get_video_id(url)
            if not video_id:
                st.error("That doesn't look like a valid YouTube link.")
                st.stop()
            try:
                text = get_transcript(video_id)
            except Exception:
                st.warning(
                    "YouTube blocked the transcript request (this happens on online servers). "
                    "Please copy the transcript from YouTube and paste it in the box above."
                )
                st.stop()

        text = text[:12000]  # keep it short enough for the free tier
        prompt = (
            "Summarize this YouTube video transcript in English using exactly these headings:\n"
            "## Overview\n(2-3 sentences)\n"
            "## Key Points\n(5-8 bullet points)\n"
            "## Conclusion\n(2-3 sentences)\n\n"
            f"Transcript:\n{text}"
        )
        with st.spinner("Summarizing..."):
            summary = ask_groq([{"role": "user", "content": prompt}])

        st.session_state.transcript = text
        st.session_state.summary = summary
        st.session_state.chat = []
    except Exception as e:
        st.error(f"Something went wrong: {e}")

# ---------- Show summary ----------
if st.session_state.summary:
    st.subheader("📝 Summary")
    st.markdown(st.session_state.summary)

# ---------- Follow-up questions ----------
if st.session_state.summary:
    st.subheader("💬 Ask about the video")
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    question = st.chat_input("Ask a follow-up question...")
    if question:
        st.session_state.chat.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        system = {
            "role": "system",
            "content": "Answer questions using only this video transcript:\n\n" + st.session_state.transcript,
        }
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                answer = ask_groq([system] + st.session_state.chat)
            st.markdown(answer)
        st.session_state.chat.append({"role": "assistant", "content": answer})

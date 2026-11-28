import streamlit as st

from core import ai, services

st.title("🌱 Beanhelp")
st.caption("Ask about your farm's money in plain language. Beanhelp only uses the records you've entered.")

if not ai.is_configured():
    st.warning("Beanhelp isn't set up yet. Add your Anthropic API key to the app's secrets as "
               "`[anthropic] api_key = \"...\"`.")
    st.stop()

if not ai.is_online():
    st.info("📴 **Beanhelp needs an internet connection.** Everything else in the app still works. "
            "Come back here when you're connected.")
    if st.button("Try again"):
        st.rerun()
    st.stop()

summaries = services.season_summaries()
if not summaries:
    st.info("Add a season and some records first, then Beanhelp can explain them.")
    st.stop()

facts = ai.build_farm_facts(summaries)
chat = st.session_state.setdefault("beanhelp_chat", [])

# ---------------------------------------------------------------- quick questions
labels = [s.label for s in summaries]
c1, c2 = st.columns([2, 1])
pick = c1.selectbox("Season", labels[::-1], label_visibility="collapsed")
quick = None
if c2.button("Explain this season", type="primary", use_container_width=True):
    quick = ai.explain_season(pick)

suggestions = ["What was my biggest cost?", "Why did my profit change?", "What rate per kg do I need to break even?"]
cols = st.columns(len(suggestions))
for col, text in zip(cols, suggestions):
    if col.button(text, use_container_width=True):
        quick = f"{text} (season {pick})"

# ---------------------------------------------------------------- conversation
for turn in chat:
    with st.chat_message(turn["role"], avatar="🌱" if turn["role"] == "assistant" else None):
        st.markdown(turn["content"])

question = st.chat_input("Ask Beanhelp a question…") or quick
if question:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="🌱"):
        result: dict = {}
        try:
            answer = st.write_stream(ai.ask(question, chat, facts, result))
        except ai.BeanhelpUnavailable as exc:
            st.error(str(exc))
            st.stop()
        if result.get("refused"):
            st.warning("Beanhelp couldn't answer that one. Try asking it a different way.")
            st.stop()
    chat += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]

if chat and st.button("Start a new conversation"):
    st.session_state["beanhelp_chat"] = []
    st.rerun()

st.caption("Beanhelp explains the figures the app has worked out. Check anything important against your records.")

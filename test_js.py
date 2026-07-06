import streamlit as st
import streamlit.components.v1 as components

st.title("Test JS")
components.html("""
<script>
window.parent.document.documentElement.style.background = "red";
</script>
""", height=0, width=0)

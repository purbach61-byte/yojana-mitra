from gnani_client import speak, transcribe, ask_llm

audio = speak("नमस्ते, मैं आपको सरकारी योजनाओं के बारे में बताऊँगा।", "hi-IN")
open("hello.wav", "wb").write(audio)
print("TTS ok, bytes:", len(audio))

print("STT:", transcribe("hello.wav"))

print("LLM:", ask_llm("Reply in simple Hindi, in two short sentences.", "PM-KISAN क्या है?"))
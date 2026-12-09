# 더메이커 체험용 Space: llama.cpp 서버에 HF의 더메이커 gguf(leeyunjai/themaker)를 띄우고 서버에 딸린 웹 대화 화면을 엶.
# 체험용 (아이 말을 저장하지 않음). 기기용 대화와 같은 대답 설정(pibo_chat.SAMPLING: 온도 0.3, 반복 벌점·DRY 끔).
FROM ghcr.io/ggml-org/llama.cpp:server
ARG LANG_MODEL=themaker-ko
ADD https://huggingface.co/leeyunjai/themaker/resolve/main/.model/llm/${LANG_MODEL}.gguf /models/model.gguf
ENV LLAMA_ARG_HOST=0.0.0.0 LLAMA_ARG_PORT=7860
EXPOSE 7860
# 기기와 같게: 대화 템플릿(--jinja), 한 자리(-np 1), 문맥 2048. 모델 파일 템플릿에 더메이커 시스템 글이 기본으로 들어 있음
ENTRYPOINT ["/app/llama-server", "-m", "/models/model.gguf", "--jinja", "-c", "2048", "-np", "1", \
            "--temp", "0.3", "--top-p", "0.9", "--top-k", "40", "--repeat-penalty", "1.0", "--dry-multiplier", "0"]

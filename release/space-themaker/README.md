---
title: 더메이커 체험
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
---

# 더메이커 체험

서큘러스 교육용 로봇 파이보·파이브레인에 들어가는 대화 모델 더메이커(Qwen3.5-0.8B 미세조정, Q4_K_M)를 웹에서 써 보는 체험 화면입니다.

- 모델: [leeyunjai/themaker](https://huggingface.co/leeyunjai/themaker)의 `.model/llm/themaker-ko.gguf`
- 실행: llama.cpp 서버와 서버에 딸린 웹 대화 화면
- 체험용입니다. 대화 내용을 저장하지 않습니다.
- 0.8B 작은 모델이라 지식 질문에는 틀린 대답을 할 수 있습니다. 로봇에서는 불빛·움직이기·보기 도구와 안전장치가 함께 동작하며, 이 화면에는 그 부분이 없습니다.

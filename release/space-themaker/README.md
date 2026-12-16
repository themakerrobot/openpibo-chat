---
title: TheMaker LLM Demo
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
license: apache-2.0
---

# TheMaker LLM Demo (더메이커 체험)

서큘러스 교육용 로봇 파이보·파이브레인에 들어가는 대화 모델 더메이커(Qwen3.5-0.8B 미세조정, Q4_K_M)를 브라우저에서 써 보는 체험 화면입니다.

- 모델은 서버가 아니라 **내 브라우저 안에서** 돕니다 (llama.cpp WASM, wllama). 대화 내용은 어디에도 보내지 않습니다.
- 위의 탭 "더메이커 (한국어)", "더메이커 (영어)"를 누르면 [leeyunjai/themaker](https://huggingface.co/leeyunjai/themaker)의 모델(약 340MB)을 받아서 엽니다. "더메이커 4B (한·영)"은 약 2.2GB라 컴퓨터(GPU)를 권합니다. 한 번 받으면 브라우저가 기억해서 다음엔 빨리 열립니다.
- "감정봇 (한·영)": 아이 말의 감정·대상을 고르고, 로봇과 같은 멘트·불빛·동작 표로 대답합니다.
- "코딩 도우미 (한국어)" (0.8B, 가벼움): 파이보·파이브레인을 고르고 하고 싶은 일을 말하면, 맞는 블록 하나를 IDE와 같은 모양으로
  그리고 그 파이썬 코드를 보여 줍니다.
- "코딩 도우미 4B (한국어)" (약 2.2GB, 컴퓨터 권장): 로봇이 할 일을 말하면 간단한 블록 프로그램(반복·만약·변수·센서 포함)을
  만들어 그리고 파이썬 코드를 보여 줍니다. 블록 이름은 code-prog.json의 스키마로 묶어 지어내지 못하게 합니다.
  복잡한 프로그램(함수, 리스트, 여러 조건이 얽힌 것)은 다루지 않습니다.
- 두 코딩 도우미 모두 모델은 블록 이름·값(또는 블록 목록 JSON)만 내고, 그림·코드는 IDE의 Blockly와 코드 생성기가 만듭니다
  (blocks.html, blockly/prog.js, 파일 출처는 blockly/NOTICE.md).
- 주소 끝에 `?model=ko`, `?model=en`, `?model=4b`, `?model=emotion`, `?model=code`, `?model=code4b`를 붙이면 바로 받아서 엽니다.
- 0.8B 작은 모델이라 지식 질문에는 틀린 대답을 할 수 있습니다. 로봇에서는 불빛·움직이기·보기 도구와 안전장치가 함께 동작하며, 이 화면은 도구를 부르는 것까지만 보여 줍니다.
- 화면 원본: [openpibo-chat/webrunner](https://github.com/themakerrobot/openpibo-chat/tree/main/webrunner)

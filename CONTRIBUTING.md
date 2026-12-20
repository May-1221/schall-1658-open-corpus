# Contributing / 參與方式

Thank you for your interest in the Schall 1658 Open Corpus.

## Ways to contribute

1. **Latin transcription corrections** — compare `latin.txt` against the BSB page images (bsb10569877) and propose fixes, citing the `[BSB p. N]` page marker.
2. **Translation review** — suggest improvements to the Traditional Chinese or German translations, quoting the Latin passage.
3. **Alignment** — add paragraph-level alignment between Latin and translations.
4. **New languages** — add translations into other languages, keeping the same episode structure.
5. **Tools** — improve `tools/build_corpus.py` or `tools/pd_podcast_pipeline.py`.

## Workflow

1. Open an issue describing the change (file, page marker or paragraph, proposed text, reason).
2. Fork the repository and create a branch.
3. Keep the existing file layout and UTF-8 encoding.
4. Run `python3 tools/build_corpus.py` and make sure it exits with code 0.
5. Open a pull request.

## Licensing of contributions

By contributing you agree that code contributions are licensed under MIT and text contributions (transcriptions, translations, notes) under CC BY 4.0. Please only contribute material that is public domain or that you have the right to license.

---

感謝你對本語料庫的關注。歡迎提出拉丁文校勘、中文／德文譯文修改、段落對齊、新語言譯文或工具改進。請在 issue 中註明檔案、頁碼或段落、建議文字與理由，並在送出 pull request 前執行 `python3 tools/build_corpus.py` 確認成功。程式碼貢獻採 MIT 授權，文字貢獻採 CC BY 4.0 授權。

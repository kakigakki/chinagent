# Journal - kaki (Part 1)

> AI development session journal
> Started: 2026-07-02

---


## 2026-07-03 M2.9 対話品質スプリント（完了）
- 全プロジェクト review → ROADMAP 改訂（M2.9/M3.1 新設、M3 半程勘誤）→ M2.9 実装まで一気に完走。4 commits。
- 根因トップ3：nano が対話を担当（設計と逆）／脚本引擎が無状態／エラー記憶が保存のみ未使用。
- before/after transcript は task の research/ に保存。M2.9 で「賢くない」は台階式に改善、次は M3 収尾（SRS 接線+回灌）。
- 教訓：SSE の静默切断を先に直したのは正解（prompt 効果判定の前提）。review の指摘も1件誤報あり（シード文永駐）＝鵜呑みにせず現物確認。

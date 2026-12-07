# pages.yml の paths 絞り込みを外す（issue #30）

## ユーザーの指示

- pages.yml の paths 外す PR 作って

## 理由

`on.push.paths: site/**` のせいで、`site/` が変わったマージでも配信が自動で走らないことがあった。`dousei/` を大量に足したマージは、GitHub が変更ファイルの先頭 300 件しか見ないため。`site/iryo.html` を含む小さなマージ（PR #29）でも走らず、手で動かした。

## やること

- `.github/workflows/pages.yml` の `paths:` を外す。`branches: [main]` と `workflow_dispatch` はそのまま
- CLAUDE.md の「公開」の説明を直す

## 影響

`site/` 以外だけのマージでも配信が走る。`site/` をそのまま上げ直すだけで、`concurrency: pages` が前の配信を取り消すので重ならない。

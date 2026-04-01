# ✈️ フライト検索ダッシュボード

SerpAPI の Google Flights API を使ったブラウザ型フライト検索ダッシュボード。

## 機能

| タブ | 内容 |
|------|------|
| ✈️ 片道・往復 | 出発地・目的地・日付を指定して検索 |
| 🌏 マルチシティ | 複数都市を経由する旅程を自由に組む |
| 📅 最安値日程探索 | 出発地を入力するだけで世界中の安い行き先を発見 |

## セットアップ

### 1. 依存パッケージをインストール

```bash
pip install -r requirements.txt
```

### 2. SerpAPI キーを設定（実データを使う場合）

```bash
cp .env.example .env
# .env を開いて SERPAPI_KEY=your_key_here を書き換える
```

SerpAPI のキーは https://serpapi.com/users/sign_up で無料取得できます。  
**キーなしでも「デモモード」でモックデータを使って動作確認できます。**

### 3. 起動

```bash
streamlit run flights/app.py
```

ブラウザが自動で開き、`http://localhost:8501` でダッシュボードが表示されます。

## 空港コードの例

| 都市 | コード |
|------|--------|
| 東京（成田） | NRT |
| 東京（羽田） | HND |
| 東京（広域） | TYO |
| 大阪 | OSA |
| ロンドン | LHR |
| パリ | CDG |
| ニューヨーク | JFK |
| バンコク | BKK |
| シンガポール | SIN |

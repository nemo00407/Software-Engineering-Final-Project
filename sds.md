下面是我幫你把這份 **《軟體設計規格書（SDS）－線上訂餐系統》** 轉成 **Markdown 格式** 的版本，可以直接用在 GitHub、HackMD、Notion 或 Markdown 編輯器中。

---

````markdown
# 軟體設計規格書 (SDS)  
## 線上訂餐系統

---

## 1. 簡介

### 1.1 文件概覽

本文件詳細說明了「線上訂餐系統」的軟體設計。此系統是一個基於 **Python Flask** 框架的 Web 應用程式，旨在提供使用者瀏覽店家、訂購商品、管理購物車以及查看訂單歷史的功能。系統同時包含一個管理員後台，用於管理店家和商品資料。

本系統使用 **Flask-SQLAlchemy** 作為 ORM（Object-Relational Mapper），並以 **SQLite** 作為後端資料庫。

### 1.2 參考文件

- [R1] `app.py`：本系統的 Flask 主程式
- [R2] Flask 官方文件
- [R3] Flask-SQLAlchemy 官方文件

---

## 2. 軟體架構概覽

本系統採用基於 Flask 的 **單體式（Monolithic）Web 應用程式架構**，所有業務邏輯、路由與資料庫模型皆定義於 `app.py` 中。

### 作業系統

本應用程式可運行於任何支援 Python 3.x 的作業系統，包括：

- Windows
- macOS
- Linux

### 高層組件

系統邏輯可劃分為以下核心模組：

- **使用者認證（User Authentication）**  
  處理註冊、登入、登出與 session 管理
- **資料庫與模型（Database & Models）**  
  定義 User、Store、Product、Order 等資料結構
- **商品瀏覽與搜尋（Product Browsing & Search）**
- **購物車管理（Cart Management）**
- **訂單處理（Order Processing）**
- **後台管理（Admin Management）**

### 資料流程

1. **Client（瀏覽器）** 發送 HTTP 請求  
2. **Flask Server** 依據 Route 分派請求  
3. **Session** 儲存登入狀態與購物車  
4. **SQLAlchemy ORM** 將 Model 轉為 SQL  
5. **SQLite Database** 儲存永久資料  

---

## 3. 軟體設計規格

### Class Diagram

（略）

---

## 3.1 資料庫與模型（Database & Models）

### 設計描述

使用 Flask-SQLAlchemy 定義核心資料結構，並透過 **多型繼承（Polymorphic Inheritance）** 區分不同使用者角色。

### 資料模型

#### User（基礎類別）

- `id`（Integer, PK）
- `username`（String, Unique）
- `password_hash`（String）
- `type`（String）

#### Customer（繼承 User）

- `polymorphic_identity = 'customer'`
- `orders`：一對多關聯至 `Order`

#### Admin（繼承 User）

- `polymorphic_identity = 'admin'`

#### Store

- `id`（Integer, PK）
- `name`（String, Unique）
- `products`：一對多關聯至 `Product`

#### Product

- `id`（Integer, PK）
- `name`（String）
- `price`（Integer）
- `store_id`（ForeignKey）

#### Order

- `id`（Integer, PK）
- `user_id`（ForeignKey）
- `items`（Text, JSON）
- `total`（Integer）
- `address`（String）
- `payment`（String）
- `time`（String）

### 初始化

- `db.create_all()`：啟動時建立資料表
- 預設建立：
  - 管理員帳號 `admin`
  - 預設店家與商品

---

## 3.2 使用者認證（User Authentication）

### 設計描述

使用 Flask **session** 管理登入狀態。

### 工作流程

#### 註冊 `/register`（POST）

1. 接收 `username`、`password`
2. 檢查帳號是否存在
3. 雜湊密碼
4. 建立 `Customer` 使用者

#### 登入 `/login`（POST）

1. 查詢使用者
2. 驗證密碼
3. 儲存 `user_id`、`username`
4. 判斷是否為 Admin
5. 依身分導向不同頁面

#### 登出 `/logout`（GET）

- `session.clear()`
- 導向登入頁

### 安全設計

- 密碼一律雜湊儲存
- 登入狀態由伺服器端 session 管理

---

## 3.3 商品瀏覽與搜尋（Product Browsing & Search）

### 首頁 `/homepage`

- 驗證登入
- 查詢所有店家與商品
- 渲染 `homepage.html`

### 搜尋 `/search`

- 使用 `ilike` 搜尋店家與商品名稱
- 渲染 `search.html`

---

## 3.4 購物車管理（Cart Management）

### 設計描述

- 購物車存於 `session['cart']`
- 結構：
  ```python
  {
    "items": [...],
    "total": 0
  }
````

### 介面

* `GET /cart`
* `POST /add_to_cart`
* `POST /update_cart`
* `POST /remove_item`

---

## 3.5 訂單處理（Order Processing）

### 結帳 `/checkout`

* GET：顯示結帳頁
* POST：

  * 接收地址與付款方式
  * 將購物車 items 序列化為 JSON
  * 建立 Order
  * 清空購物車

### 訂單紀錄 `/orders`

* 查詢使用者訂單
* 將 JSON 反序列化後顯示

---

## 3.6 後台管理（Admin Management）

### 管理頁 `/manage`

* 顯示所有店家與商品
* 提供新增表單

### 新增店家 `/add_store`

* 檢查名稱是否重複
* 新增 Store

### 新增商品 `/add_product`

* 驗證價格
* 新增 Product

### 安全機制

* 使用 `@admin_required` decorator
* 檢查 `session['is_admin']`

---

## 4. SOUP（Software of Unknown Provenance）

第三方套件：

* `flask`
* `flask_sqlalchemy`
* `sqlalchemy`
* `werkzeug.security`

Python 內建模組：

* `os`
* `json`
* `datetime`
* `functools`

---

## 5. 關鍵需求

### CR-1：資料安全性

* **需求**：密碼不可明文儲存
* **實現**：使用 `generate_password_hash`

### CR-2：權限控管

* **需求**：僅管理員可管理店家與商品
* **實現**：`is_admin` + `@admin_required`

### CR-3：訂單資料完整性

* **需求**：購物車內容完整保存
* **實現**：JSON 序列化儲存訂單內容

```

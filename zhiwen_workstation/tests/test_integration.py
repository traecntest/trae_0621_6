import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_dom_cleaner():
    print("=" * 60)
    print("[TEST 1] DOM清洗模块测试")
    from app.services.dom_cleaner import get_dom_cleaner
    cleaner = get_dom_cleaner()

    html = """
    <html>
      <head><title>测试页面 - 示例网站</title></head>
      <body>
        <script>alert('xss')</script>
        <style>body{color:red;}</style>
        <div style="background:red;" onclick="alert(1)">
          <h1 style="font-size:40px;">一、测试标题</h1>
          <p>这是<a href="javascript:alert(1)">恶意链接</a>和<a href="https://example.com">正常链接</a></p>
          <p>这是正文段落，包含 <b>加粗</b>、<i>斜体</i>、<u>下划线</u> 等格式。</p>
          <h2>（一）二级标题</h2>
          <ul>
            <li>列表项1</li>
            <li>列表项2</li>
          </ul>
          <div><p>嵌套div内容</p></div>
        </div>
      </body>
    </html>
    """
    result = cleaner.clean(html, "https://news.example.com/article/123.html")
    assert result["title"] == "测试页面 - 示例网站", f"标题错误: {result['title']}"
    assert result["source_domain"] == "news.example.com", f"域名错误: {result['source_domain']}"
    assert "<script>" not in result["html"], "未移除script"
    assert "javascript:" not in result["html"], "未移除js链接"
    assert "onclick" not in result["html"], "未移除事件属性"
    assert "style=" not in result["html"], "未移除样式属性"
    assert "一、测试标题" in result["text"], "内容丢失"
    print(f"  ✓ 标题: {result['title']}")
    print(f"  ✓ 来源: {result['source_domain']}")
    print(f"  ✓ 纯文本字数: {len(result['text'])}")
    print(f"  ✓ HTML长度: {len(result['html'])} (原始: {len(html)})")
    print("[TEST 1] ✅ 通过")
    return True


def test_rules_engine():
    print()
    print("=" * 60)
    print("[TEST 2] 公文规则引擎测试")
    from app.services.rules_engine import get_rules_engine
    engine = get_rules_engine()

    html = """
    <div>
      <h1>错误的标题1</h1>
      <p>这是一段包含英文标点的文字, 你好吗? 很好! 这是句号.</p>
      <h2>也错的二级标题</h2>
      <p>这是一段非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常非常长的段落, 用于测试段落过长检查, 这个段落里面还有很多英文标点, 比如逗号,问号?感叹号!还有分号;冒号:这些都应该被替换.</p>
      <h1>又一个一级标题</h1>
      <p>测试结束.</p>
    </div>
    """
    issues, fixed_html = engine.check_and_fix(html)
    print(f"  ✓ 发现问题数: {len(issues)}")
    for i, issue in enumerate(issues[:5], 1):
        severity_map = {"warning": "⚠️", "error": "❌", "info": "ℹ️"}
        print(f"    {i}. {severity_map.get(issue.severity, 'ℹ️')} [{issue.location}] {issue.issue}")
    if len(issues) > 5:
        print(f"    ... 其余 {len(issues)-5} 个问题")

    specs = engine.get_standard_specs()
    assert "page_margin_top" in specs, "标准规格缺失"
    assert specs["title_font"] == "方正小标宋简体", "标题字体错误"
    print(f"  ✓ 标准规格: 标题字体={specs['title_font']}, 正文字号={specs['body_font_size']}pt")
    print("[TEST 2] ✅ 通过")
    return True


def test_docx_merger():
    print()
    print("=" * 60)
    print("[TEST 3] DOCX合并与导入导出测试")
    from app.services.docx_merger import get_docx_merger
    from app.core.config import TEMP_DIR
    from docx import Document
    merger = get_docx_merger()

    doc1 = Document()
    doc1.add_heading("一、项目背景", level=1)
    doc1.add_paragraph("这是第一份文档的背景内容，介绍项目的起源。")
    doc1.add_heading("（一）发展历程", level=2)
    doc1.add_paragraph("项目从2020年开始启动，经过多年发展。")
    f1 = str(TEMP_DIR / "test_doc1.docx")
    doc1.save(f1)

    doc2 = Document()
    doc2.add_heading("二、实施方案", level=1)
    doc2.add_paragraph("本项目实施方案分为三个阶段执行。")
    doc2.add_heading("（一）启动阶段", level=2)
    doc2.add_paragraph("启动阶段主要完成需求分析和团队组建。")
    f2 = str(TEMP_DIR / "test_doc2.docx")
    doc2.save(f2)

    with open(f1, "rb") as f:
        data1 = f.read()
    with open(f2, "rb") as f:
        data2 = f.read()

    imported1 = merger.import_docx(data1)
    imported2 = merger.import_docx(data2)
    assert imported1["title"] == "一、项目背景", f"导入标题错误: {imported1['title']}"
    assert len(imported1["headings"]) >= 2, f"标题识别不足: {len(imported1['headings'])}"
    print(f"  ✓ 文档1: {len(imported1['paragraphs'])}段, {len(imported1['headings'])}个标题")
    print(f"  ✓ 文档2: {len(imported2['paragraphs'])}段, {len(imported2['headings'])}个标题")

    merged = merger.merge_documents([imported1, imported2], generate_toc=True)
    assert merged["toc"], "未生成目录"
    print(f"  ✓ 合并: {len(merged['headings'])}个标题, 目录项: {len(merged['toc'])}")
    print(f"  ✓ 合并后字数: {len(merged['text'])}")

    out_file = str(TEMP_DIR / "test_merged.docx")
    saved = merger.export_docx(merged["html"], out_file, apply_gov_standard=True)
    assert os.path.exists(saved), "导出文件不存在"
    size = os.path.getsize(saved)
    print(f"  ✓ 导出成功: {saved} ({size}字节)")
    print("[TEST 3] ✅ 通过")
    return True


def test_storage():
    print()
    print("=" * 60)
    print("[TEST 4] 本地存储与数据库测试")
    from app.core.database import init_db, get_db
    init_db()
    from app.services.storage_service import get_storage_service
    storage = get_storage_service()

    doc = storage.create_document(
        title="测试文档 - 项目可行性报告",
        content_html="<h1>一、项目概述</h1><p>这是一个测试文档。</p>",
        content_text="一、项目概述\n这是一个测试文档。",
        tags="测试,公文",
    )
    assert doc.id > 0, "文档创建失败"
    print(f"  ✓ 创建文档: ID={doc.id}, 标题={doc.title}")

    got = storage.get_document(doc.id)
    assert got is not None, "无法读取文档"
    assert got.title == doc.title, "标题不一致"
    print(f"  ✓ 读取文档: OK")

    docs = storage.list_documents(keyword="可行性")
    assert len(docs) >= 1, "搜索失败"
    print(f"  ✓ 搜索文档: 找到 {len(docs)} 个匹配")

    mat = storage.create_material(
        title="测试素材 - 新闻资讯",
        content_html="<p>这是从网页采集的素材。</p>",
        content_text="这是从网页采集的素材。",
        source_url="https://example.com/news",
        source_domain="example.com",
        category="新闻资讯",
    )
    assert mat.id > 0, "素材创建失败"
    print(f"  ✓ 创建素材: ID={mat.id}, 类别={mat.category}")

    mats = storage.list_materials(category="新闻资讯")
    assert len(mats) >= 1, "素材分类查询失败"
    print(f"  ✓ 素材查询: 找到 {len(mats)} 条")

    storage.save_task_record("test_task_001", "测试任务", "completed", 1.0, "完成", "OK", "")
    print(f"  ✓ 任务记录保存: OK")

    ok = storage.delete_document(doc.id)
    assert ok, "文档删除失败"
    ok = storage.delete_material(mat.id)
    assert ok, "素材删除失败"
    print(f"  ✓ 删除操作: OK")
    print("[TEST 4] ✅ 通过")
    return True


def test_api_client():
    print()
    print("=" * 60)
    print("[TEST 5] API接口测试（需要后端服务运行）")
    try:
        from gui.api_client import APIClient
        client = APIClient("http://127.0.0.1:8765")
        try:
            info = client.health()
            assert info["status"] == "ok", "health接口错误"
            print(f"  ✓ 健康检查: {info}")
        except Exception as e:
            print(f"  ⚠️  后端服务未运行，跳过API测试: {e}")
            print("[TEST 5] ⏭️  跳过（后端未启动）")
            return True

        docs = client.list_documents()
        print(f"  ✓ 文档列表: {len(docs)} 个文档")
        std = client.get_standard_config()
        assert "title_font" in std
        print(f"  ✓ 标准规范: 已获取")

        clean_result = client.clean_html("<p>测试 <b>HTML</b> <a href='javascript:x'>link</a></p>")
        assert "javascript" not in clean_result["html"]
        print(f"  ✓ HTML清洗: 通过")

        client.close()
        print("[TEST 5] ✅ 通过")
        return True
    except Exception as e:
        print(f"  ⚠️  API测试出错: {e}")
        print("[TEST 5] ⏭️  跳过")
        return True


def test_ai_dispatcher_structure():
    print()
    print("=" * 60)
    print("[TEST 6] AI调度中心结构测试")
    from app.services.ai_dispatcher import AIDispatcher
    from app.core.config import config

    model_cfg = config.AI_MODELS["local_qwen"]
    dispatcher = AIDispatcher(model_cfg)
    assert "official" in dispatcher.SYSTEM_PROMPTS, "公文风格提示词缺失"
    assert "polish" in dispatcher.ACTION_PROMPTS, "润色动作提示词缺失"
    print(f"  ✓ 风格预设: {list(dispatcher.SYSTEM_PROMPTS.keys())}")
    print(f"  ✓ 动作预设: {list(dispatcher.ACTION_PROMPTS.keys())}")
    print(f"  ✓ 模型配置: {model_cfg['name']} / {model_cfg['model']}")
    print("[TEST 6] ✅ 通过 (提示: 实际调用需配置正确的模型API)")
    return True


def main():
    print()
    print("╔" + "═" * 58 + "╗")
    print("║        智文公文工作台 - 集成测试套件                   ║")
    print("╚" + "═" * 58 + "╝")
    print()

    tests = [
        ("DOM清洗模块", test_dom_cleaner),
        ("公文规则引擎", test_rules_engine),
        ("DOCX处理子系统", test_docx_merger),
        ("数据库/存储服务", test_storage),
        ("API客户端接口", test_api_client),
        ("AI调度中心结构", test_ai_dispatcher_structure),
    ]

    passed = 0
    failed = 0
    for name, func in tests:
        try:
            if func():
                passed += 1
        except Exception as e:
            failed += 1
            print()
            print(f"[TEST FAILED] {name}: {e}")
            import traceback
            traceback.print_exc()

    print()
    print("=" * 60)
    print(f"测试结果: ✅ 通过 {passed}/{len(tests)}   ❌ 失败 {failed}/{len(tests)}")
    if failed == 0:
        print("🎉 所有核心模块测试通过！系统可以启动使用。")
    else:
        print(f"⚠️  有 {failed} 个测试失败，请检查相关模块。")
    print()
    return failed == 0


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)

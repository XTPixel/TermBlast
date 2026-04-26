# research_test_samples

此目录用于存放演示用论文 PDF 及对应提取结果 JSON 快照。

## 文件说明

### SoK_Audio_Watermarking_sample.json

演示数据：基于论文 "SoK: How Robust is Audio Watermarking in Generative AI models?" 的术语提取结果快照。

包含：
- 6 个核心术语示例
- 3 条术语关联关系
- 完整的术语数据结构（定义、例句、学术搭配、同义词、标签等）

### 使用方法

此 JSON 文件可作为：
1. **LLM 返回格式验证**：导入时对比 LLM 返回的 JSON 结构
2. **功能测试**：用于端到端测试，无需上传真实 PDF
3. **数据迁移**：可导入到其他 TermBlast 实例

### 导入测试

```bash
# 启动服务后，使用以下 API 导入 JSON
curl -X POST http://localhost:5000/api/terms \
  -H "Content-Type: application/json" \
  -d @research_test_samples/SoK_Audio_Watermarking_sample.json
```

## 添加新样本

如需添加新的演示样本：
1. 将 PDF 放入此目录
2. 运行 TermBlast 导入该 PDF
3. 导出 JSON 快照并重命名为 `{论文缩写}_sample.json`
4. 更新本目录的 README
# 大模型提示词工程优化与效果对比研究
本项目为人工智能课程大作业，对比四类提示词（零样本、Few‑Shot、CoT、自校验）在AI简答题上的输出效果。

## 环境依赖
Python >=3.9
安装依赖：
pip install -r requirements.txt

## 运行步骤
1. 在本地配置好大模型API密钥，写入.env文件
2. 运行 run_exp.py 批量调用模型，获取回答
3. 人工打分完成后，运行 merge_and_plot.py 统计得分、生成对比png图表
4. 评估指标：准确性、完整性、清晰度，0~5分，双人打分取平均值

## 项目文件说明
- test_questions.csv：测试AI简答题数据集
- run_exp.py：批量调用大模型API
- score_final.csv：双人人工打分结果
- merge_and_plot.py：分数统计，生成可视化图片
- requirements.txt：Python第三方库依赖

[TOC]



下面所有文件都是/Users/liuheidi/Desktop开头的，是刘桂嘉电脑的路径，如果文件GenoPhe3D放在另外一台电脑/Users/liuheidi/Desktop需要改变，其他不变

所有数据都是切割后小的测试数据

# 0.所有步骤

# 1.第一步图片分割和初步颜色提取

需要的代码在“/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/”里面

```shell
/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/AbaloneYOLO.py
/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/patterns_best.pt
/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/threeparts_best.pt

AbaloneYOLO.py 是运行和数据处理程序，threeparts_best.pt 是鲍鱼身体区域分割模型，patterns_best.pt 是鲍鱼表面斑纹分割模型；三者共同完成鲍鱼图像的自动分割、颜色提取和表型数据统计。

1. AbaloneYOLO.py
这是程序的主脚本，相当于整个分析流程的“控制中心”。主要负责：
读取鲍鱼原始照片
加载两个 YOLO 分割模型
识别鲍鱼的足底、足部边缘和上足区域
识别鲍鱼表面的斑纹
将斑纹进一步分成深色斑纹和浅色斑纹
计算各区域的面积、颜色和面积占比
输出分割图片、颜色块及 CSV 统计表
2. threeparts_best.pt
这是鲍鱼三个身体区域的 YOLO 模型权重文件。
它不是普通代码，而是模型训练后保存的参数，负责识别：
pedalsole：足底
pedal_margins：足部边缘
epipodium：上足区域
文件名中的 best 表示这是训练过程中效果较好的模型版本，.pt 是 PyTorch 模型文件格式。
3. patterns_best.pt
这是鲍鱼斑纹分割模型的权重文件，负责从照片中识别鲍鱼表面的斑纹区域。
模型首先给出斑纹的初步分割结果，随后 AbaloneYOLO.py 再结合颜色和亮度信息，将斑纹区分为：
深色斑纹
浅色斑纹
非斑纹区域
```

分割的照片都在文件里/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/abalone_picture，集合有20张照片

## 1.1.软件设计界面

![exec-4da3ddea-ce44-4ea6-a100-dea1b4d8d735](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/exec-4da3ddea-ce44-4ea6-a100-dea1b4d8d735.png)

## 1.2.运行代码

```shell
python /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/AbaloneYOLO.py -i /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/abalone_picture -o /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output --model-3parts /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/threeparts_best.pt --model-pattern /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/patterns_best.pt --pattern '*-2' --ext jpg jpeg png --deep-color-mode nth_darkest --deep-color-rank 2 --deep-min-bin-pixels 100
```

### 1.2.1.参数解释

```shell
-i .../abalone_picture
输入路径。程序从这个文件夹读取待分析的鲍鱼照片。

-o .../result_output
输出文件夹。不存在时自动创建；结果图片和 region_data.csv 都保存在这里。

--model-3parts .../threeparts_best.pt
三部位分割模型，识别：
pedalsole：足底
pedal_margins：足部边缘
epipodium：上足/外套相关区域

--model-pattern .../patterns_best.pt
斑纹分割模型，用于识别 patterns 区域。

--pattern '*-2'
只处理文件名以 -2 结尾的图片，不包含扩展名。例如：
001-2.jpg：处理
abalone-2.png：处理
001-1.jpg：不处理
单引号用于避免 * 被命令行提前展开。

--ext jpg jpeg png
只读取这三种图片格式。当前匹配可能区分大小写，因此 .JPG 不一定能被读取。

--deep-color-mode nth_darkest
深色斑纹代表色的计算方式采用“第 N 黑”，而不是出现次数最多的颜色。
该参数只影响深色斑纹的代表颜色，不改变分割区域。

--deep-color-rank 2
选择第二黑的有效颜色作为深色斑纹代表色：
1：最黑
2：第二黑
3：第三黑
选择第二黑通常可以避开纯黑阴影、缝隙或拍摄噪声。

--deep-min-bin-pixels 100
一个颜色分组至少包含 100 个像素，才有资格参与“第几黑”的排序。少于 100 个像素的颜色会被当作小面积噪声或阴影忽略。
如果没有任何颜色达到 100 个像素，程序会退回到“主色”计算方法。

这三个深色参数合起来的意思是：
将深色斑纹像素按相近颜色分组，忽略少于 100 像素的小颜色组，再从剩余颜色中选择第二黑的颜色作为代表色。


下面软件里面的参数已经设置好了适合鲍鱼足肌，不用手动改动参数
命令中没有写出、但会使用的主要默认参数包括：
--pattern-mode split：把同一张图的斑纹分成深色和浅色
--conf 0.25：三部位模型置信度阈值
--pattern-conf 0.20：斑纹模型置信度阈值
--iou 0.7：YOLO 重叠结果筛选阈值
--deep-delta-L 8.0：深浅斑纹的亮度差阈值
--brightness-threshold 25：计算颜色时过滤极暗像素
--color-bin-size 16：把相近颜色归入同一个颜色分组
--recursive 未启用：不会读取输入文件夹的子文件夹
```

### 1.2.2.正确运行会在屏幕打印出的结果

```shell

### 下面是代码的正常运行打印结果
[INFO] Loading 3-parts model: Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/threeparts_best.pt
[INFO] Loading pattern model: /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/script/patterns_best.pt
[INFO] Processing: B2010-2.png
[INFO] Processing: B2050-2.png
[INFO] Processing: B2069-2.png
[INFO] Processing: B501-2.png
[INFO] Processing: B506-2.png
[INFO] Processing: B531-2.png
[INFO] Processing: B536-2.png
[INFO] Processing: B550-2.png
[INFO] Processing: B574-2.png
[INFO] Processing: B584-2.png
[INFO] Processing: B594-2.png
[INFO] Processing: B643-2.png
[INFO] Processing: B645-2.png
[INFO] Processing: B677-2.png
[INFO] Processing: B710-2.png
[INFO] Processing: B717-2.png
[INFO] Processing: B787-2.png
[INFO] Processing: B957-2.png
[INFO] Processing: B968-2.png
[INFO] Processing: B976-2.png

[OK] All images processed.
[OK] Outputs dir: //Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output
[OK] CSV saved to: /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output/region_data.csv
```

这一步的输出结果以样本/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/abalone_picture/B501-2.png为例

<img src="https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/202608112206393.png" alt="image-20260811220644170" style="zoom:33%;" />

输出的结果在文件/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output里面

### 1.2.3.文件输出结果解释

![image-20260811230808888](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811230808888.png)

![image-20260811230827440](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811230827440.png)

![image-20260811230846845](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811230846845.png)

![image-20260811230934127](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811230934127.png)

![image-20260811231001738](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811231001738.png)

![image-20260811231016755](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811231016755.png)

![image-20260811231039042](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811231039042.png)

![image-20260811231053468](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811231053468.png)

![image-20260811231116754](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260811231116754.png)

### 1.2.4.需要展示的图片

![image-20260813212714455](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260813212714455.png)

![image-20260813212756509](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260813212756509.png)

```shell
以路径下`/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/abalone_picture`的`B501-2.png`样本为例，软件结果页面需要展示路径下`/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output`以下11张图片和`region_data.csv`里面的2个参数，其他中间输出图片不用展示。

展示时建议分为三部分：
一、原始图片
1. `B501-2.png`  
   页面名称：原始图片
二、区域分割结果
2. `B501-2_pedalsole_only.png`  
   页面名称：足底分割结果
3. `B501-2_pedal_margins_only.png`  
   页面名称：唇边分割结果
4. `B501-2_epipodium_only.png`  
   页面名称：上足整体分割结果
5. `B501-2_epipodium_pattern_deep_only.png`  
   页面名称：上足深色斑纹分割结果
6. `B501-2_epipodium_nonpattern_only.png`  
   页面名称：上足非斑纹分割结果
三、区域代表颜色
7. `B501-2_pedalsole_color_patch.png`  
   页面名称：足底代表颜色
8. `B501-2_pedal_margins_color_patch.png`  
   页面名称：唇边代表颜色
9. `B501-2_epipodium_color_patch.png`  
   页面名称：上足整体代表颜色
10. `B501-2_epipodium_pattern_deep_color_patch.png`  
    页面名称：上足深色斑纹代表颜色
11. `B501-2_epipodium_nonpattern_color_patch.png`  
    页面名称：上足非斑纹代表颜色
页面建议按照“原始图片—分割结果—代表颜色”的顺序排列。分割图片和对应的颜色色块最好上下对应或并排展示，方便比较。
软件开发时不要固定写死 `B501-2`，应根据用户当前选择的样本编号，自动拼接并读取对应文件。例如选择 B506 后，自动读取以 `B506-2_` 开头的结果文件。
以下图片属于程序中间结果，当前页面不需要展示：
- `*_full_mask.png`
- `*_full_keep_inside_white_outside.png`
- `*_epipodium_pattern_only.png`
- `*_epipodium_pattern_color_patch.png`
- `*_epipodium_pattern_light_only.png`
- `*_epipodium_pattern_light_color_patch.png`
`region_data.csv` 保留作为后续颜色校正和数值统计的输入文件，里面这个文件里面还有2个指标需要展示，斑纹和非斑纹面积。
四、斑纹与非斑纹面积
面积数据从 region_data.csv 中读取，面积单位为像素数。
页面需要展示：
同时可以展示面积占比：
12.上足深色斑纹占比：读取 patterns_deep_pct 列（Excel第M列）
13.上足非斑纹占比：读取 nonpattern_pct 列（Excel第S列）
以B501为例：
上足深色斑纹占比：59.16%
上足非斑纹占比：40.84%
软件应根据当前样本名称，在 image_name 列中找到对应行。例如当前选择B501，就查找 B501-2.png 所在行，再读取相应的面积和占比字段。

```

### 1.2.5.这一步所有逻辑

```shell
# 鲍鱼图像分割与颜色提取软件输出说明

## 1. 软件功能

本软件用于自动处理鲍鱼腹面照片，利用两个训练完成的 YOLO 图像分割模型识别鲍鱼的不同组织区域和表面斑纹，并提取各区域的面积及代表颜色。

软件主要完成以下任务：

1. 分割鲍鱼足底、唇边和上足区域；
2. 识别上足表面的斑纹；
3. 将斑纹进一步区分为深色斑纹和浅色斑纹；
4. 生成各区域的独立分割图片；
5. 提取各区域的代表颜色并生成颜色展示色块；
6. 将面积、颜色和占比结果汇总到 CSV 文件中。

## 2. 本次运行情况

本次共读取并处理20张以“-2”结尾的鲍鱼照片，包括 `B501-2.png`、`B506-2.png`、`B2010-2.png` 等样本。

运行日志中没有出现图片处理失败信息，程序最终显示：

- 20张图片均已完成处理；
- 分割图片和颜色色块保存在 `result_output` 文件夹；
- 所有样本的数值结果汇总在 `region_data.csv` 中。

## 3. 输出结果的分类

每个鲍鱼样本主要产生三类结果。

### 第一类：区域分割图片

文件名以 `_only.png` 结尾。这类图片保留目标组织区域，其余区域使用统一背景填充，便于查看和检查模型的分割效果。

### 第二类：代表颜色色块

文件名以 `_color_patch.png` 结尾。色块展示程序从相应组织区域提取出的代表颜色，可用于直观比较不同样本和不同组织区域的颜色差异。

### 第三类：数值结果表

`region_data.csv` 汇总所有样本的区域面积、代表颜色和面积占比，是第一步图像分割与初步颜色提取的最终数据输出，也是第二步颜色校正程序的输入数据。

当前颜色尚未经过标准色卡校正，因此属于相机拍摄条件下获得的初步颜色结果，不能直接作为最终校正颜色使用。

## 4. 以B501样本为例

原始图片为：

`B501-2.png`

程序对该图片产生以下主要结果。

### 4.1 鲍鱼整体结果

- `B501-2_full_mask.png`  
  鲍鱼整体二值掩膜。白色区域表示识别到的鲍鱼，黑色区域表示背景。

- `B501-2_full_keep_inside_white_outside.png`  
  鲍鱼整体抠图。按照当前程序实际输出，鲍鱼区域保留原始颜色，外部背景填充为黑色。

### 4.2 组织区域分割结果

- `B501-2_pedalsole_only.png`  
  足底区域的分割结果。

- `B501-2_pedal_margins_only.png`  
  唇边区域的分割结果。

- `B501-2_epipodium_only.png`  
  上足整体区域的分割结果。

### 4.3 上足斑纹分割结果

- `B501-2_epipodium_pattern_only.png`  
  上足全部斑纹的分割结果，包括深色和浅色斑纹。

- `B501-2_epipodium_pattern_deep_only.png`  
  上足深色斑纹的分割结果。

- `B501-2_epipodium_pattern_light_only.png`  
  上足浅色斑纹的分割结果。

- `B501-2_epipodium_nonpattern_only.png`  
  按当前程序定义，为上足区域中排除深色斑纹后的结果。该区域仍可能包含浅色斑纹。

### 4.4 颜色展示结果

- `B501-2_pedalsole_color_patch.png`：足底代表颜色；
- `B501-2_pedal_margins_color_patch.png`：唇边代表颜色；
- `B501-2_epipodium_color_patch.png`：上足整体代表颜色；
- `B501-2_epipodium_pattern_color_patch.png`：全部斑纹代表颜色；
- `B501-2_epipodium_pattern_deep_color_patch.png`：深色斑纹代表颜色；
- `B501-2_epipodium_pattern_light_color_patch.png`：浅色斑纹代表颜色；
- `B501-2_epipodium_nonpattern_color_patch.png`：排除深色斑纹后区域的代表颜色。

## 5. B501的数值结果
B501在 `region_data.csv` 中的主要结果如下：
| 区域 | 面积（像素） | 十六进制颜色 | RGB |
|---|---:|---|---|
| 足底 | 121620 | `#889767` | (136, 151, 103) |
| 唇边 | 312650 | `#5b4a39` | (91, 74, 57) |
| 上足整体 | 532902 | `#c9c6b7` | (201, 198, 183) |
| 全部斑纹 | 359881 | `#a79987` | (167, 153, 135) |
| 深色斑纹 | 315239 | `#2a180b` | (42, 24, 11) |
| 浅色斑纹 | 44642 | `#c9ba9b` | (201, 186, 155) |
| 排除深色斑纹后的区域 | 217663 | `#c9c6b7` | (201, 198, 183) |
斑纹面积占上足整体面积的比例为：
- 全部斑纹：67.53%
- 深色斑纹：59.16%
- 浅色斑纹：8.38%
- 排除深色斑纹后的区域：40.84%
面积单位是像素数。斑纹占比均以上足整体面积为分母计算。
## 6. 软件分析流程中的位置

本步骤属于GenoPhe3D流程的第一步：

原始鲍鱼照片  
→ YOLO组织和斑纹分割  
→ 区域面积统计  
→ 初步颜色提取  
→ 输出分割图片、颜色色块和 `region_data.csv`  
→ 第二步颜色校正  
→ 获得校正后的颜色表型数据

因此，第一步的主要作用是确定“测量哪个组织区域”并获得各区域未经校正的初始颜色值；第二步再利用标准色卡或颜色转换模型校正拍摄设备和光照造成的颜色偏差。


```

### 1.2.6.第一步在完整流程中的位置

```
原始鲍鱼照片
→ 第一步：组织和斑纹分割
→ 提取各区域初始颜色及面积
→ region_data.csv
```

# 2.第二步颜色校正

这一步不需要展示但是在运行步骤3.gwas定位的之前运行2.颜色校正这一步。就是对1.第一步图片分割和初步颜色提取的最终文件/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output/region_data.csv里面的颜色做校色

目的是服务下面3.gwas定位的表型，提供校色后的表型文件

所有代码都在/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/

```shell
color_calibration.py 是颜色校正和数据处理程序，region_data.csv 是第一步生成的初步颜色数据，real_sorted.txt 是鲍鱼足底的真实 Lab 颜色数据，color_card.txt 是标准色卡的拍摄颜色与真实颜色对照数据；四者共同完成鲍鱼不同身体区域的颜色校正，并输出最终的 Lab 颜色表型数据。

color_calibration.py
	这是第二步的主脚本，相当于颜色校正流程的“控制中心”。主要负责：
	读取第一步生成的 region_data.csv
	读取鲍鱼足底的真实 Lab 颜色数据
	读取标准色卡颜色数据
	将初步 HEX/RGB 颜色转换为颜色模型特征
	建立拍摄颜色与真实 Lab 颜色之间的校正关系
	校正足底、唇边、上足、深色斑纹和非斑纹的颜色
	输出各区域校正后的 L、a、b 数值
	生成 pred_calibrated.tsv 颜色校正结果表

region_data.csv
	这是第一步“图像分割和初步颜色提取”生成的结果文件，也是第二步的主要输入文件。
	文件中包含：
	样本名称
	各身体区域的面积
	斑纹和非斑纹面积占比
	足底、唇边、上足、斑纹及非斑纹的初步 HEX/RGB 颜色
	这些颜色尚未经过标准颜色校正，会受到相机、光照和白平衡的影响。

real_sorted.txt
	这是部分鲍鱼样本足底的真实 CIE Lab 颜色数据，主要包含：
	SampleID：样本编号
	Pedal_sole_L：足底真实明度
	Pedal_sole_a：足底真实红—绿色值
	Pedal_sole_b：足底真实黄—蓝色值
	该文件用于建立鲍鱼足底拍摄颜色与真实颜色之间的关系，并校正每个样本的整体颜色偏差。

color_card.txt
	这是标准色卡的拍摄颜色与真实 Lab 颜色对照文件，主要包含：
	pictureRGB：色卡在照片中的拍摄颜色
	real_L：色卡标准明度
	real_a：色卡标准红—绿色值
	real_b：色卡标准黄—蓝色值
	程序通过比较色卡拍摄颜色与标准颜色，校正相机、光照和拍摄环境造成的颜色偏差。

pred_calibrated.tsv
	这是第二步生成的主要结果文件。
	/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/pred_calibrated.tsv
	文件中保存足底、唇边、上足、深色斑纹和非斑纹区域校正后的 CIE Lab 颜色数据。
	其中：
	L：颜色明度，数值越大表示颜色越亮
	a：红—绿色轴，正值偏红，负值偏绿
	b：黄—蓝色轴，正值偏黄，负值偏蓝

pred_calibrated.tsv 
	是第二步的最终输出结果，可用于后续颜色表型统计和数据分析。
```

## 2.1.软件设计界面

![exec-b36a5cdc-2e3d-4c77-836d-f3e8fd4c3aa3](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/exec-b36a5cdc-2e3d-4c77-836d-f3e8fd4c3aa3.png)

## 2.2.运行代码

```
python /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/color_calibration.py   --all /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/region_data.csv   --real /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/real_sorted.txt   --color-card /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/color_card.txt   --out /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/result_output/pred_calibrated.tsv   --sole-prefix pedalsole   --margins-prefix pedal_margins   --margins-L-dL-shrink 1.0
```

```
python color_calibration.py   --all region_data.csv   --real real_sorted.txt   --color-card color_card.txt   --out pred_calibrated.tsv   --sole-prefix pedalsole   --margins-prefix pedal_margins   --margins-L-dL-shrink 1.0
```



第二步接收第一步生成的 `region_data.csv`，结合鲍鱼足底实测 Lab 数据和标准色卡数据，对足底、唇边、上足、斑纹及非斑纹区域的初始颜色进行校正，最终输出各区域校正后的 CIE L*a*b* 颜色表型。

### 2.2.1.需要的程序和数据文件

程序及辅助数据位于：

```
/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/
```

需要以下三个固定文件：

```
color_calibration.py
real_sorted.txt
color_card.txt
```

此外，还需要读取第一步生成的(这一步也同时放在/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/目录下，是550张完整图片的颜色数据。测试数据时用完整550张照片的颜色提前表型文件，这个/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output/目录下面是20张小测试集的数据，为什么不用这个是只有20个表型，gwas结果不好看。为了第3步测试数据gwas结果好看，测试数据读的是/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/region_data.csv，真实读取的还是/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output/region_data.csv这个)：

```
/Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output/region_data.csv
```

1. `color_calibration.py`

颜色校正主程序，主要负责：

- 读取第一步提取的各区域初始颜色；
- 将十六进制颜色转换为 RGB、线性RGB和初始Lab特征；
- 读取鲍鱼足底实测Lab数据；
- 读取标准色卡的真实颜色和照片颜色；
- 建立稳健颜色校正模型；
- 对各组织区域进行颜色校正；
- 对唇边使用单独的稳健回归和样本级校正；
- 输出校正后的L*、a*、b*数值和模型诊断文件。

2. `real_sorted.txt`

鲍鱼足底实测Lab数据，包含以下字段：

```
SampleID
Pedal_sole_L
Pedal_sole_a
Pedal_sole_b
```

其中：

- `SampleID`：样本编号，例如 `B501`；
- `Pedal_sole_L`：足底实测明度；
- `Pedal_sole_a`：足底红—绿色度；
- `Pedal_sole_b`：足底黄—蓝色度。

当前文件包含550个样本的足底实测数据。

3. `color_card.txt`

标准色卡数据，包含以下字段：

```
colorID
realRGB
pictureRGB
real_L
real_a
real_b
```

其中：

- `realRGB`：标准色卡的真实RGB颜色；
- `pictureRGB`：照片中提取到的色卡颜色；
- `real_L`、`real_a`、`real_b`：标准色块的真实Lab值。

该文件用于学习拍照环境、光照和相机造成的颜色偏差。

### 2.2.2.软件处理逻辑

第二步的总体流程为：

```
第一步的 region_data.csv
        ↓
读取各组织区域的初始十六进制颜色
        ↓
匹配 real_sorted.txt 中的足底实测Lab
        ↓
结合 color_card.txt 建立颜色校正模型
        ↓
校正足底、上足、斑纹和非斑纹颜色
        ↓
对唇边执行单独的稳健校正
        ↓
输出各区域最终校正后的L*、a*、b*
```

普通组织区域使用“足底实测数据＋标准色卡数据”建立校正模型。

唇边颜色与其他组织区域差异较大，因此使用单独的稳健回归模型。唇边模型主要利用足底实测数据进行样本级锚定，以减少不同照片之间的光照漂移。

### 2.2.3.运行命令

为了避免相对路径导致文件找不到，软件中建议全部使用绝对路径：

```
python /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/color_calibration.py \
  --all /Users/liuheidi/Desktop/GenoPhe3D/step1_image_segmentation/result_output/region_data.csv \
  --real /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/real_sorted.txt \
  --color-card /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/scripts/color_card.txt \
  --out /Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/result_output/pred_calibrated.tsv \
  --sole-prefix pedalsole \
  --margins-prefix pedal_margins \
  --margins-L-dL-shrink 1.0
```

软件正式封装时不要固定写死用户电脑上的 `/Users/liuheidi/...` 路径，应根据软件安装目录和第一步输出目录自动生成路径。

### 2.2.4.参数解释

`--all`

第一步生成的主数据表：

```
region_data.csv
```

文件必须包含：

- `image_name`；
- 各组织区域的 `*_color` 十六进制颜色列。

例如：

```
pedalsole_color
pedal_margins_color
epipodium_color
patterns_deep_color
epipodium_nonpattern_color
```

`--real`

足底实测Lab数据：

```
real_sorted.txt
```

程序根据样本编号，将第一步结果与足底实测数据匹配。

例如：

```
B501-2.jpg → B501
B506-2.png → B506
```

`--color-card`

标准色卡数据：

```
color_card.txt
```

用于校正照片颜色与真实颜色之间的系统偏差。

`--out`

主输出文件路径：

```
pred_calibrated.tsv
```

TSV表示制表符分隔的文本表格，可以使用Excel打开，也可以由软件直接读取。

`--sole-prefix pedalsole`

指定足底相关列的前缀为：

```
pedalsole
```

例如程序会读取：

```
pedalsole_color
```

并生成：

```
pedalsole_L_final_model
pedalsole_a_final_model
pedalsole_b_final_model
```

`--margins-prefix pedal_margins`

指定唇边相关列的前缀为：

```
pedal_margins
```

程序会对唇边使用单独的颜色校正方法。

`--margins-L-dL-shrink 1.0`

控制唇边L*明度的样本级校正强度。

```
1.0：使用完整校正
0.7：使用70%的校正量
0：不应用该项校正
```

目前已经针对鲍鱼数据设置为 `1.0`，软件页面不需要让普通用户修改。

### 2.2.5.正常运行时的屏幕信息

最后结果输出在：/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/result_output/

正常运行时会出现类似信息：

```
== 读取数据 ==
== 运行：其它部位 model；唇边 physical-huber + shrink + relfix ==
[OK] 已输出：.../pred_calibrated.tsv
[OK] model统计：.../pred_calibrated_summary_model.tsv
[OK] model每样本Δ：.../pred_calibrated_deltas_model.tsv
[OK] 唇边统计：.../pred_calibrated_summary_margins_physical_huber_relfix.tsv
[INFO] 唇边最终L列：pedal_margins_L_final_model
[INFO] prefixes = [...]
[INFO] margins_L_dL_shrink = 1.0
```

软件应同时检查：

1. 程序退出状态为成功；
2. 输出文件存在；
3. 输出文件不是空文件；
4. `pred_calibrated.tsv` 中包含 `*_L_final_model`、`*_a_final_model` 和 `*_b_final_model` 字段。

### 2.2.6.输出文件

运行完成后，在/Users/liuheidi/Desktop/GenoPhe3D/step2_color_calibration/result_output/ 目录下生成四个文件。

1. `pred_calibrated.tsv`

这是第二步最主要的输出文件，也是后续第3步gwas定位分析和软件页面需要读取的文件。

该文件保留第一步的面积、占比和初始颜色字段，同时增加：

- 样本编号；
- 足底实测Lab；
- 各区域的初步预测Lab；
- 样本校正偏移量；
- 各区域最终校正后的Lab。

软件和后续统计分析应优先使用以 `_final_model` 结尾的字段，不要使用 `_pred0` 作为最终结果。

2. `pred_calibrated_summary_model.tsv`

普通组织区域颜色校正模型的统计摘要，包含：

- `channel`：L、a、b通道；
- `r_sole_pred0_vs_real`：足底初步预测值与实测值的相关系数；
- `n_train_pairs`：参与模型拟合的样本数量。

该文件用于模型运行检查，不需要在普通用户页面展示。

这里的相关系数来自模型拟合数据，不能直接表述为独立测试集准确率。

3. `pred_calibrated_deltas_model.tsv`

每个样本的颜色校正偏移量，包含：

```
SampleID
dL
da
db
```

分别表示L*、a*和b*通道的样本级校正量。

该文件是模型诊断和结果追溯文件，不需要在普通用户页面展示。

4. `pred_calibrated_summary_margins_physical_huber_relfix.tsv`

唇边专用模型的统计摘要，记录：

- 参与拟合的样本数；
- 唇边稳健回归拟合情况；
- 明度校正系数；
- 相对明度修正前后的相关性和离散程度。

该文件用于检查唇边校正模型，不需要在普通用户页面展示。

如果修改 `--out` 的文件名，另外三个诊断文件也会根据主输出文件名自动改变。

### 2.2.7.软件页面需要读取的最终字段

软件页面只需要从 `pred_calibrated.tsv` 中读取以下最终校正字段：

| 页面区域     | L*字段                               | a*字段                               | b*字段                               |
| ------------ | ------------------------------------ | ------------------------------------ | ------------------------------------ |
| 足底         | `pedalsole_L_final_model`            | `pedalsole_a_final_model`            | `pedalsole_b_final_model`            |
| 唇边         | `pedal_margins_L_final_model`        | `pedal_margins_a_final_model`        | `pedal_margins_b_final_model`        |
| 上足整体     | `epipodium_L_final_model`            | `epipodium_a_final_model`            | `epipodium_b_final_model`            |
| 上足深色斑纹 | `patterns_deep_L_final_model`        | `patterns_deep_a_final_model`        | `patterns_deep_b_final_model`        |
| 上足非斑纹   | `epipodium_nonpattern_L_final_model` | `epipodium_nonpattern_a_final_model` | `epipodium_nonpattern_b_final_model` |

其中：

- L*表示明度，范围为0～100，数值越大表示颜色越明亮；
- a*为正时偏红，为负时偏绿；
- b*为正时偏黄，为负时偏蓝。

页面建议将每个区域显示为：

```
足底：L* = 47.77，a* = 0.80，b* = 14.38
```

显示时保留两位小数。

### 2.2.8.以B501为例

软件应首先通过 `image_name` 或 `SampleID` 查找对应样本：

```
image_name = B501-2.jpg
SampleID = B501
```

B501当前校正结果为：

| 区域         | L*    | a*   | b*    |
| ------------ | ----- | ---- | ----- |
| 足底         | 47.77 | 0.80 | 14.38 |
| 唇边         | 45.95 | 4.69 | 15.38 |
| 上足整体     | 57.68 | 3.32 | 11.79 |
| 上足深色斑纹 | 46.27 | 6.04 | 16.80 |
| 上足非斑纹   | 57.68 | 3.32 | 11.79 |

这些数值来自 `pred_calibrated.tsv` 中对应区域的 `_final_model` 字段。

### 2.2.9.软件开发要求

1. 第二步必须在第一步成功生成 `region_data.csv` 后运行。
2. `region_data.csv` 的实际路径作为 `--all` 参数动态传入。
3. `real_sorted.txt` 和 `color_card.txt` 作为软件固定资源文件保存。（如果使用者可以提供能更好进行校正，所以需要这个参数不提供就默认读取测试集的，提供就读取提供的）
4. 所有运行路径使用绝对路径。
5. 软件运行期间应显示“正在进行颜色校正”。
6. 程序成功后读取 `pred_calibrated.tsv`。
7. 页面只展示最终的 `_final_model` 字段。
8. `_pred0`、`dL_m`、`dL_aff`、`before_relfix` 和 `L_rel_resid` 等字段属于中间计算结果，不向普通用户展示。
9. 三个summary/deltas文件作为后台诊断文件保留。
10. 如果样本在 `real_sorted.txt` 中没有对应的足底实测值，程序会使用训练样本的平均偏移量补充；软件可将此类样本标记为“无个体实测锚定”。
11. 如果输入文件缺列、文件不存在或模型运行失败，软件应显示具体错误，不能只显示“运行失败”。
12. 第二步完成后，软件应提供 `pred_calibrated.tsv` 的查看和导出功能。

### 2.2.10.第二步在完整流程中的位置

```
原始鲍鱼照片
→ 第一步：组织和斑纹分割
→ 提取各区域初始颜色及面积
→ region_data.csv
→ 第二步：颜色校正
→ pred_calibrated.tsv
→ 获得各组织区域最终L*a*b*颜色表型
→ 后续表型统计和遗传分析
```

# 3.第三步基于Multi-ResNet的鲍鱼不同足部区域颜色表型预测

## 3.1.软件设计界面

![exec-c276c1f2-01a6-4bbd-bcac-eac55e50d1ee](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/exec-c276c1f2-01a6-4bbd-bcac-eac55e50d1ee.png)

## 3.2.运行代码

```shell
python /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/MultiResNet_SHAP.py \
  --mode predict \
  --ref_snp /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/train_genotype_transposed_top2000.txt \
  --ref_phe /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/new_train_lab_phe.txt \
  --cand_snp /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/test_genotype_transposed_top2000.txt \
  --output /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts \
  --n_models 5 \
  --epochs 100 \
  --batch_size 64
```

### 3.2.1.参数解释

需要的代码在“`/Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/`”里面。

```
/Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/MultiResNet_SHAP.py
```

`MultiResNet_SHAP.py` 是鲍鱼颜色表型预测和模型数据处理程序。第三步使用脚本中的 `predict` 模式，根据参考群体的 SNP 基因型和已知 CIE Lab 颜色表型（ L* ，a* ，b* ）训练 Multi-ResNet模型，然后根据候选群体的 SNP 基因型预测鲍鱼不同足部区域的颜色表型。

该脚本同时包含第三步“表型预测”和第四步“模型可解释性分析”两种功能：

```
--mode predict：第三步，颜色表型预测
--mode explain：第四步，SHAP可解释性分析
```

本节只使用 `--mode predict`，不运行第四步的 SHAP贡献性分析。

MultiResNet_SHAP.py

这是第三步的主脚本，相当于整个颜色表型预测流程的“控制中心”。主要负责：

读取参考群体的 SNP 基因型数据
读取参考群体已知的 L、a、b 颜色表型数据
读取需要进行表型预测的候选群体 SNP 基因型数据
建立基于残差网络的 Multi-ResNet预测模型
通过Bagging方法训练多个独立的表型预测模型
利用多个模型分别预测候选鲍鱼的颜色表型
计算多个模型预测结果的平均值
输出每个候选鲍鱼样本预测得到的 L、a、b 数值

模型最终预测三个 CIE Lab 颜色参数：

```
L：颜色明度，数值越大表示颜色越亮
a：红—绿色轴，正值偏红，负值偏绿
b：黄—蓝色轴，正值偏黄，负值偏蓝
```

程序每次运行预测一个身体区域的颜色表型。足底、唇边、上足整体、深色斑纹和非斑纹区域需要分别准备对应的参考表型文件，并分别运行预测程序。

软件最终需要汇总展示以下区域的预测结果：

```
pedalsole：足底颜色表型预测
pedal_margins：唇边颜色表型预测
epipodium：上足整体颜色表型预测
patterns_deep：上足深色斑纹颜色表型预测
epipodium_nonpattern：上足非斑纹颜色表型预测
```

每个区域输出预测的 `L*`、`a*` 和 `b*` 数值，用于展示软件根据鲍鱼 SNP 基因型预测不同足部区域颜色表型的能力。

程序的主要输出文件命名格式为：

```
候选SNP文件名.pred_lab.txt
```

输出文件主要包含：

```
ID：候选鲍鱼样本编号
L：预测的明度
a：预测的红—绿色值
b：预测的黄—蓝色值
```

### 3.2.2.具体运行

````shell
###############################
`--mode predict`
```
--mode predict
```
指定程序运行“表型预测”模式。
该模式主要完成：
- 训练Multi-ResNet模型；
- 预测候选群体的Lab颜色表型；
- 输出预测结果。
它不会执行第四步的SHAP贡献性分析。
################################
`--ref_snp`
```
--ref_snp /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/train_genotype_transposed_top2000.txt
```
指定参考群体，也就是训练群体的SNP基因型文件。
文件名中的：
```
train：训练群体
genotype：基因型数据
transposed：已经按照模型需要的格式进行了转置
top2000：使用筛选出的前2000个SNP标记
```
程序利用这些SNP数据学习基因型与颜色表型之间的关系。
文件一般应满足：
- 第一行为列名；
- 第一列为样本编号；
- 后面的列为SNP基因型；
- 每一行代表一个鲍鱼样本。
################################
`--ref_phe`
```
--ref_phe /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/new_train_lab_phe.txt
```
指定参考群体的真实颜色表型文件。
文件必须包含：
```
L
a
b
```
三个表型列分别表示：
- `L`：颜色明度；
- `a`：红—绿色值；
- `b`：黄—蓝色值。
`new_train_lab_phe.txt` 是删除重复表头后得到的训练表型文件。
该文件中的样本必须与：
```
train_genotype_transposed_top2000.txt
```
完全对应，包括：
- 样本数量一致；
- 样本排列顺序一致；
- 每一行代表同一个样本。
当前程序主要按照行顺序对应基因型和表型，没有根据样本编号重新排序。

################################
`--cand_snp`
```
--cand_snp /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/test_genotype_transposed_top2000.txt
```
指定需要预测颜色表型的候选群体或测试群体SNP文件。
程序读取该文件中的SNP基因型，并为每个样本预测：
```
L*
a*
b*
```
该文件必须与训练基因型文件保持一致：
- SNP位点数量相同；
- SNP位点名称相同；
- SNP排列顺序相同；
- 基因型编码方式相同。
也就是说，训练文件和预测文件都应该使用同一组前2000个SNP。

################################
`--output`
```
--output /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts
```
指定预测结果保存文件夹。
程序会根据 `--cand_snp` 的文件名自动生成结果文件。
当前预测文件名为：
```
test_genotype_transposed_top2000.txt
```
因此输出文件为：
```
test_genotype_transposed_top2000.pred_lab.txt
```
完整路径为：
```
/Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/test_genotype_transposed_top2000.pred_lab.txt
```
输出文件包含：
```
ID
L
a
b
```
其中：
- `ID`：预测群体样本编号；
- `L`：预测明度；
- `a`：预测红—绿色值；
- `b`：预测黄—蓝色值。
如果输出文件已经存在，重新运行程序会覆盖原文件。

################################
`--n_models 5`
```
--n_models 5
```
指定训练5个Bagging Multi-ResNet模型。
程序会对参考群体进行5次有放回随机抽样，每次使用抽取的样本训练一个独立模型：
```
训练模型1
训练模型2
训练模型3
训练模型4
训练模型5
```
然后使用5个模型分别预测测试群体，最后计算平均值：
```
最终预测值 = 5个模型预测值的平均值
```
使用多个模型可以降低单个模型随机训练造成的结果波动。
模型数量越多：
- 预测结果可能更加稳定；
- 训练时间更长；
- 需要更多计算资源。
脚本默认值也是5。

################################
`--epochs 100`
```
--epochs 100
```
指定每个Multi-ResNet模型训练100轮。
一轮表示模型完整学习一次训练数据。
一般来说：
- 训练轮数太少，模型可能没有充分学习；
- 训练轮数增加，运行时间也会增加；
- 训练轮数过多，可能产生过拟合。
当前设置为100轮，也是脚本的默认值。
因为需要训练5个模型，所以实际执行的是：
```
5个模型 × 每个模型100轮
```

################################
`--batch_size 64`
```
--batch_size 64
```
指定每次向模型输入64个样本进行参数更新。
例如训练集有550个样本，程序会将样本分成若干批次，每批最多64个样本。
较大的批次：
- 计算速度通常更快；
- 占用更多内存或显存。
较小的批次：
- 占用内存较少；
- 模型更新次数更多；
- 运行时间可能增加。
当前设置为64，也是脚本的默认值。
## 参数汇总
| 参数           | 作用                | 当前设置                |
| -------------- | ------------------- | ----------------------- |
| Python脚本     | 指定运行程序        | `MultiResNet_SHAP.py`   |
| `--mode`       | 选择运行模式        | `predict`               |
| `--ref_snp`    | 训练群体SNP文件     | 前2000个SNP             |
| `--ref_phe`    | 训练群体真实Lab表型 | `new_train_lab_phe.txt` |
| `--cand_snp`   | 预测群体SNP文件     | 前2000个SNP             |
| `--output`     | 结果保存文件夹      | `scripts`               |
| `--n_models`   | Bagging模型数量     | 5                       |
| `--epochs`     | 每个模型训练轮数    | 100                     |
| `--batch_size` | 每批训练样本数      | 64                      |

## 软件界面中的设置建议
普通使用者需要选择：
```
参考群体SNP文件
参考群体Lab表型文件
预测群体SNP文件
结果输出文件夹
```
以下参数已经适用于当前测试流程，可以放入“高级设置”，默认不需要修改：
```
模型类型：Multi-ResNet Ensemble
Bagging模型数量：5
训练轮数：100
批次大小：64
```
需要注意：这条命令一次只能预测一个区域的一组 `L*、a*、b*`。如果要预测足底、唇边、斑纹和非斑纹，需要分别准备各区域的参考表型文件并分别运行。
````

### 3.2.3.预测表型如果有真实表型可以验证预测准确性

软件/Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/corr.py

```shell
python /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/corr.py \
  --prediction /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/test_genotype_transposed_top2000.pred_lab.txt \
  --true /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/scripts/test_lab_phe.txt \
  --output /Users/liuheidi/Desktop/GenoPhe3D/step3_phenotype_prediction/result_output
```

```shell
参数说明
参数	是否必填	说明
--prediction	是	预测结果文件路径，至少包含 ID、L、a、b
--true	是	真实表型文件路径，至少包含 ID、L、a、b
--output	是	结果输出目录；不存在时自动创建
输入文件格式
预测结果示例：
ID	L	a	b
B2021	51.22339	5.27273	21.94625
B2043	42.78592	1.27920	16.62486
真实结果示例：
ID	L	a	b
B2021	55.38	7.04	24.85
B2043	45.92	4.22	21.40
脚本支持：
.csv：逗号分隔。
其他扩展名：空格或 Tab 分隔。
预测列也可以命名为 L_pred、a_pred、b_pred。
真实值列也可以命名为 L_true、a_true、b_true。
如果没有名为 ID 的列，脚本会把第一列当作 ID。
预测文件和真实文件通过 ID 匹配，只评估两个文件中都存在的样本。
5. 输出结果
输出文件固定为：
result_output/prediction_evaluation_Lab.txt
内容结构：
trait	r	p	MAE	RMSE
L	...	...	...	...
a	...	...	...	...
b	...	...	...	...
指标含义：
r：Pearson 相关系数，越接近 1 表示预测趋势越一致。
p：相关性显著性；通常 < 0.05 表示相关性具有统计显著性。
MAE：平均绝对误差，越小越好。
RMSE：均方根误差，越小越好，对较大误差更敏感。
运行时还会输出匹配情况，例如：
Matched rows: 55 / pred=55 / true=55
如果匹配数量为 0，通常表示两个文件中的 ID 写法不一致。
```

### 3.2.4.第三步在完整流程中的位置

```
原始鲍鱼照片
→ 第一步：组织和斑纹分割
→ 提取各区域初始颜色及面积
→ region_data.csv
→ 第二步：颜色校正
→ pred_calibrated.tsv
→ 获得各组织区域最终 L*a*b* 颜色表型
→ 第三步：表型预测
→ 输入参考群体基因型和 L*a*b* 颜色表型
→ 训练 MTRN 深度学习模型
→ 预测候选样本的 L*a*b* 颜色表型
→ 输出预测结果及训练好的模型文件
```

# 4.第四步Multi-ResNet的SHAP贡献性排序和重要贡献位点的GWAS结果

## 4.1.软件设计界面˛

![exec-e6a3fc4f-fcbd-4c54-8194-8ef962bcc947](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/exec-e6a3fc4f-fcbd-4c54-8194-8ef962bcc947.png)

## 4.2.运行代码

### 4.2.1.分析目的与总体流程

为解释 Multi-ResNet 模型对鲍鱼不同足部区域颜色表型的预测依据，采用 SHAP 方法量化各 SNP 对 L\*、a\*、b\* 输出的贡献。分析首先计算每个样本、每个性状和每个 SNP 的 SHAP 值，然后以所有解释样本的平均绝对 SHAP 值作为位点重要性指标，并按贡献值从高到低排序。最后，将高贡献 SNP 与独立 GWAS 分析获得的显著或提示性关联位点进行交叉比较，从而筛选同时具有模型预测贡献和统计遗传学证据的候选位点。

需要注意，`MultiResNet_SHAP.py` 负责模型训练、SHAP 计算和 SNP 贡献性排序，不包含 GWAS 检验。GWAS 的 Manhattan 图、QQ 图、效应值和显著性结果应由 PLINK、GEMMA、GAPIT 或其他 GWAS 软件单独生成含有每个SNP的p值的文件后，再与 SHAP 排序结果整合。

### 4.2.2.SHAP 分析参数

解释模式除使用参考基因型、参考表型和输出目录外，还需要重点设置以下参数：

| 参数           | 说明与建议                                                   |
| -------------- | ------------------------------------------------------------ |
| `--models_dir` | 已训练模型所在目录。若存在 `MTRN_model_*.h5`，程序直接加载；若不存在，程序按照给定参数重新训练并保存模型。 |
| `--n_models`   | 集成模型数量。数量增加通常能够提高结果稳定性，但会增加训练和解释时间。 |
| `--n_bg`       | Deep SHAP 背景样本数，用于近似模型输出的基线分布。           |
| `--n_explain`  | 计算 SHAP 的样本数。正式分析建议解释全部样本，可设为 `0`。   |
| `--epochs`     | 仅在模型目录中没有可加载模型、需要重新训练时生效。           |
| `--batch_size` | 仅在重新训练模型时控制训练批次大小。                         |

### 4.2.3.SHAP 贡献性排序的具体运行

对参考群体全部样本进行解释的示例命令如下：

正常效果比较好的参数

```bash
python /Users/liuheidi/Desktop/GenoPhe3D/step4_/scripts/MultiResNet_SHAP.py \
  --mode explain \
  --ref_snp /Users/liuheidi/Desktop/GenoPhe3D/step4_/scripts/train_genotype_transposed_top2000.txt \
  --ref_phe /Users/liuheidi/Desktop/GenoPhe3D/step4_/scripts/new_train_lab_phe.txt \
  --output  /Users/liuheidi/Desktop/GenoPhe3D/step4_/result_output \
  --n_bg 100 \
  --n_explain 0 \
  --n_models 5 \
  --epochs 100 \
  --batch_size 64
```

下面是运行比较快的参数

```shell
python /Users/liuheidi/Desktop/GenoPhe3D/step4_/scripts/MultiResNet_SHAP.py \
  --mode explain \
  --ref_snp /Users/liuheidi/Desktop/GenoPhe3D/step4_/scripts/train_genotype_transposed_top2000.txt \
  --ref_phe /Users/liuheidi/Desktop/GenoPhe3D/step4_/scripts/new_train_lab_phe.txt \
  --output  /Users/liuheidi/Desktop/GenoPhe3D/step4_/result_output \
  --n_bg 10 \
  --n_explain 20 \
  --n_models 5 \
  --epochs 10 \
  --batch_size 64
```

```
python mtrn.py \
  --mode explain \
  --ref_snp train_genotype_transposed_top2000.txt \
  --ref_phe new_train_lab_phe.txt \
  --output  /data/liuguijia/pve/pedalsole_final_model_lab/test \
  --n_bg 10 \
  --n_explain 20 \
  --n_models 5 \
  --epochs 10 \
  --batch_size 64
```



首次运行时，如果 `models` 目录中不存在 `MTRN_model_*.h5`，程序会训练并保存模型；再次运行时会直接加载已有模型。为了保证不同重复分析之间可比较，正式分析时应固定训练集、模型文件以及 SHAP 背景样本和解释样本。当前脚本未设置随机种子，如需严格复现，应在代码中统一设置 NumPy 和 TensorFlow 随机种子。

### 4.2.4.SHAP 输出文件及解释

本次分析实际解释了 **495 个样本、5480 个 SNP**。原始 SHAP 数组还包含 3 个辅助输入，因此数组维度为 `495 × 5483`。

| 输出文件                                 | 内容                                           |
| ---------------------------------------- | ---------------------------------------------- |
| `kernel_shap_ensemble_L.npy`             | 每个样本、每个输入特征对预测值 L* 的 SHAP 贡献 |
| `kernel_shap_ensemble_a.npy`             | 对预测值 a* 的 SHAP 贡献                       |
| `kernel_shap_ensemble_b.npy`             | 对预测值 b* 的 SHAP 贡献                       |
| `kernel_shap_ensemble_exp_ids.npy`       | 被解释样本的编号及排列顺序，共 495 个          |
| `kernel_shap_ensemble_bg_idx.npy`        | 作为 SHAP 背景数据的样本行号，共 100 个        |
| `shap_snp_importance_L_sorted.tsv`       | 按 SNP 对 L* 的平均绝对贡献降序排列            |
| `shap_snp_importance_a_sorted.tsv`       | 按 SNP 对 a* 的平均绝对贡献降序排列            |
| `shap_snp_importance_b_sorted.tsv`       | 按 SNP 对 b* 的平均绝对贡献降序排列            |
| `shap_snp_importance_overall_sorted.tsv` | 按三个性状的综合贡献降序排列                   |

解释模式生成两类结果。第一类为原始 SHAP 数组：

```text
kernel_shap_ensemble_L.npy
kernel_shap_ensemble_a.npy 
kernel_shap_ensemble_b.npy 
kernel_shap_ensemble_exp_ids.npy
kernel_shap_ensemble_bg_idx.npy
```

其中，前三个文件分别保存 L\*、a\*、b\* 的集成 SHAP 值；`exp_ids` 保存被解释样本 ID；`bg_idx` 保存背景样本索引。

第二类为 SNP 贡献性排序表：

```text
shap_snp_importance_L_sorted.tsv
shap_snp_importance_a_sorted.tsv
shap_snp_importance_b_sorted.tsv
shap_snp_importance_overall_sorted.tsv
```

各文件包含 `SNP、abs_SHAP_L、abs_SHAP_a、abs_SHAP_b、abs_SHAP_overall` 五列。`abs_SHAP_L`、`abs_SHAP_a` 和 `abs_SHAP_b` 分别表示 SNP 对三个颜色性状的平均绝对贡献；`abs_SHAP_overall` 为三个性状平均绝对 SHAP 值的算术平均，用于衡量位点对 Lab 综合颜色表型的总体贡献。

画贡献位点2个页面展示图使用/Users/liuheidi/Desktop/GenoPhe3D/step4_model_interpretation/scripts/shap_snp_importance_a_sorted.tsv

![image-20260819171642475](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260819171642475.png)

![image-20260819172444667](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260819172444667.png)

2个图画图代码

```R

library(dplyr)
library(tidyr)
library(ggplot2)
library(readr)

# =========================
# 0) 读文件
# =========================
file <- "/Users/liuheidi/Desktop/GenoPhe3D/step4_model_interpretation/scripts/shap_snp_importance_a_sorted.tsv"

# gene.txt 通常是 tab 分隔（\t）
df <- readr::read_delim(file, delim = "\t", show_col_types = FALSE)

# 如果你读出来只有 1 列，改用（择一）：
# df <- readr::read_csv(file, show_col_types = FALSE)  # 逗号分隔
# df <- readr::read_tsv(file, show_col_types = FALSE)  # tab 分隔

# 检查列名
print(names(df))

# =========================
# 1) 确保数值列是 numeric
# =========================
cols <- c("abs_SHAP_L", "abs_SHAP_a", "abs_SHAP_b", "abs_SHAP_overall")

df <- df %>%
  mutate(across(all_of(cols), as.numeric)) %>%
  drop_na(SNP, all_of(cols))

# =========================
# 2) 排序（overall 最大在上）
# =========================
df2 <- df %>%
  arrange(desc(abs_SHAP_b))

# 可选：只画 top N
df2 <- df2 %>% slice_head(n = 11)

# =========================
# 3) 每列 min-max 归一化到 [0,1]
# =========================
df_scaled <- df2 %>%
  mutate(across(all_of(cols), ~{
    rng <- range(.x, na.rm = TRUE)
    if (diff(rng) == 0) 0 else (.x - rng[1]) / diff(rng)
  }))

# =========================
# 4) 转长表画 heatmap + 数字
# =========================
plot_df <- df_scaled %>%
  pivot_longer(cols = all_of(cols), names_to = "Metric", values_to = "Value") %>%
  mutate(
    Metric = factor(Metric, levels = cols),
    SNP    = factor(SNP, levels = rev(df2$SNP))  # 第一行在最上
  )

p <- ggplot(plot_df, aes(x = Metric, y = SNP, fill = Value)) +
  geom_tile(color = "white", linewidth = 0.4) +
  geom_text(aes(label = sprintf("%.2f", Value)), size = 3) +
  scale_fill_gradient2(
    low = "#6e7097",
    mid = "#f3f3f4",
    high = "#c84e49",
    midpoint = 0.5,
    limits = c(0, 1)
  ) +
  labs(x = NULL, y = NULL, fill = NULL) +
  
  # ✅ y 轴标签放右边
  scale_y_discrete(position = "right") +
  
  theme_minimal(base_size = 12) +
  theme(
    panel.grid = element_blank(),
    
    # ✅ x 轴标签反方向 45 度（-45）
    axis.text.x = element_text(angle = -45, hjust = 0, vjust = 1),
    
    # y 轴文字大小
    axis.text.y = element_text(size = 9),
    
    legend.position = "right"
  )

print(p)

# 可选：保存
ggsave("/Users/liuguijia/Desktop/pedalsole_b_shap_heatmap.png", p, width = 5, height = 4.4, dpi = 1000)
ggsave("/Users/liuguijia/Desktop/pedalsole_b_shap_heatmap.pdf", p, width = 5, height = 4.4, dpi = 300)

# =========================
# 5) Overall SHAP 横向柱状图
# =========================

bar_df <- df_scaled %>%
  arrange(desc(abs_SHAP_overall)) %>%
  slice_head(n = 10) %>%
  mutate(
    SNP = factor(SNP, levels = rev(SNP))
  )

p_bar <- ggplot(
  bar_df,
  aes(x = abs_SHAP_overall, y = SNP)
) +
  geom_col(
    fill = "#4C72B0",
    width = 0.55
  ) +
  
  # 柱子右侧显示数值
  geom_text(
    aes(label = sprintf("%.2f", abs_SHAP_overall)),
    hjust = -0.15,
    size = 3.8
  ) +
  
  # 给右侧数字留空间
  scale_x_continuous(
    limits = c(0, max(bar_df$abs_SHAP_overall) * 1.15),
    expand = c(0, 0)
  ) +
  
  labs(
    title = "Top SNPs by Overall Contribution",
    x = "Mean |SHAP| (Overall)",
    y = NULL
  ) +
  
  theme_classic(base_size = 12) +
  
  theme(
    plot.title = element_text(
      size = 14,
      face = "plain",
      hjust = 0
    ),
    
    axis.text.y = element_text(
      size = 10
    ),
    
    axis.text.x = element_text(
      size = 10
    ),
    
    axis.title.x = element_text(
      size = 12
    ),
    
    axis.line.y = element_blank(),
    axis.ticks.y = element_blank(),
    
    plot.margin = margin(
      t = 10,
      r = 25,
      b = 10,
      l = 10
    )
  )

print(p_bar)

# 保存
ggsave(
  "/Users/liuguijia/Desktop/pedalsole_b_shap_barplot.png",
  p_bar,
  width = 6,
  height = 4.4,
  dpi = 1000
)

ggsave(
  "/Users/liuguijia/Desktop/pedalsole_b_shap_barplot.pdf",
  p_bar,
  width = 6,
  height = 4.4
)


```

gwas的图，提供使用者可画可不画

要通过gwas的软件生成/Users/liuheidi/Desktop/GenoPhe3D/step4_model_interpretation/scripts/pedalsole_b_final_model.assoc.txt

才能画

代码为

```R

library(CMplot)
library(dplyr)

# =========================
# 0) 设置：选择哪一列 + 取前多少个
# =========================
shap_metric <- "abs_SHAP_b"   # 可选：abs_SHAP_L / abs_SHAP_a / abs_SHAP_b / abs_SHAP_overall
topN <- 4000

# =========================
# 1) 读 GWAS 结果
# =========================
chrzea <- read.table(
  "/Users/liuheidi/Desktop/GenoPhe3D/step4_model_interpretation/scripts/pedalsole_b_final_model.assoc.txt",
  header = TRUE,
  sep    = "\t",
  stringsAsFactors = FALSE
)

new_dfze <- data.frame(
  SNP         = chrzea$rs,
  Chromosome  = chrzea$chr,
  Position    = chrzea$ps,
  pedalsole_b = chrzea$p_wald
)

# CMplot 用 chr_pos 作为 SNP id（确保与 SHAP 表一致）
new_dfze <- new_dfze %>%
  mutate(SNP = paste(Chromosome, Position, sep = "_"))

# =========================
# 2) 读 SHAP 排名结果
# =========================
shap <- read.table(
  "/Users/liuheidi/Desktop/GenoPhe3D/step4_model_interpretation/scripts/shap_snp_importance_b_sorted.tsv",
  header = TRUE,
  sep    = "\t",
  stringsAsFactors = FALSE
)

# =========================
# 3) 检查列是否存在
# =========================
if (!shap_metric %in% colnames(shap)) {
  stop(paste0(
    "shap_metric = '", shap_metric, "' 不在 shap 表里。\n",
    "shap 表可用列：", paste(colnames(shap), collapse = ", ")
  ))
}

# =========================
# 4) 取 shap_metric 的 TopN SNP
# =========================
shap_top <- shap %>%
  arrange(desc(.data[[shap_metric]])) %>%
  slice_head(n = topN)

highlight_snps <- intersect(new_dfze$SNP, shap_top$SNP)

cat("Selected SHAP column:", shap_metric, "\n")
cat("TopN:", topN, "\n")
cat("N highlighted SNPs (after intersect with GWAS):", length(highlight_snps), "\n")

# =========================
# 5) 画 Manhattan 图并高亮 TopN
# =========================
p <- CMplot(
  new_dfze,
  plot.type     = "m",
  threshold     = c(0.05/3218573, 0.01/3218573),
  threshold.lty = c(1, 2),
  threshold.lwd = c(1, 1),
  threshold.col = c("black", "grey"),
  amplify       = TRUE,
  bin.size      = 1e6,
  chr.den.col   = c("#7a7c9e", "#ffffff", "#fd0000"),
  signal.col    = c("grey", "grey"),
  signal.cex    = c(1, 1),
  
  highlight     = highlight_snps,
  highlight.col = "#c06c62",
  highlight.cex = 1.2,
  
  file        = "png",
  dpi         = 1000,
  file.output = TRUE,
  verbose     = TRUE,
  col         = c("#868c8f", "#4b7aa9")
)


p_qq <- CMplot(
  new_dfze,
  plot.type     = "q",
  conf.int      = TRUE,          # QQ图置信区间
  conf.int.col  = "grey",
  
  # QQ图对角线（y=x）的线型/线宽/颜色也用这三个参数控制
  threshold.lty = 1,
  threshold.lwd = 1,
  threshold.col = "black",
  
  file        = "pdf",
  dpi         = 300,
  file.output = TRUE,
  file.name   = "pedalsole_b",
  verbose     = TRUE
)


```

4.2.5.第三步在完整流程中的位置

```shell
原始鲍鱼照片
→ 第一步：组织和斑纹分割
→ 第二步：颜色校正
→ 获得各组织区域最终 L*a*b* 颜色表型
→ 第三步：表型预测与 MTRN 模型训练
→ 获得预测结果和集成模型文件
→ 第四步：模型解释
→ 对集成模型执行 SHAP 特征贡献分析
→ 计算每个 SNP 对 L*、a* 和 b* 预测结果的贡献
→ 生成 SNP 贡献热图和重要性排序
→ 输出 SHAP 原始数值及 SNP 重要性排序表
```

```shell
原始鲍鱼照片
→ 第一步：组织和斑纹分割
→ region_data.csv
→ 第二步：颜色校正
→ pred_calibrated.tsv
→ 获得各组织区域最终 L*a*b* 颜色表型
→ 第三步：表型预测
→ 训练 MTRN 集成模型并预测候选样本表型
→ 输出预测结果和 MTRN_model_*.h5
→ 第四步：模型解释
→ SHAP 特征贡献分析
→ 计算 L*、a*、b* 及综合 SNP 重要性
→ 输出 SHAP 数组、SNP 排名表及可视化结果
```

# 5.最后软件页面展示的图写了python脚本也可以画就不用更换环境

画图在/Users/liuheidi/Desktop/GenoPhe3D/5picture/plot_interpretation.py这个路径下面

![image-20260819233739837](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260819233739837.png)

![image-20260819233757582](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260819233757582.png)

![image-20260819233809818](https://iocas.oss-cn-qingdao.aliyuncs.com/XiaMenUniversity/image-20260819233809818.png)

## 如何运行

````shell
# GenoPhe3D 模型解释绘图程序运行与参数说明

## 1. 程序用途

`plot_interpretation.py` 用于将 GenoPhe3D 第四步产生的 SHAP SNP 重要性结果和 GWAS 关联分析结果绘制为以下三类图片：

1. **SHAP 贡献热图**：比较同一批 SNP 对 L\*、a\*、b\* 和综合表型的贡献。
2. **Top SNP 柱状图**：按照指定 SHAP 指标展示贡献最高的 SNP。
3. **GWAS Manhattan 图**：展示全基因组关联分析结果，并可用红色突出显示 SHAP 重要 SNP。

程序使用 Python、Pandas 和 Matplotlib，可在无网络、无图形界面的 Linux 服务器以及离线桌面软件的后台进程中运行，不依赖 R。

---

## 2. 文件准备

建议将脚本放在第四步分析目录中，例如：

```text
step4_model_interpretation/
└── scripts/
    ├── plot_interpretation.py
    ├── shap_snp_importance_b_sorted.tsv
    ├── pedalsole_b_final_model.assoc.txt
    └── result_output/
```

其中：

- `plot_interpretation.py`：本绘图程序。
- `shap_snp_importance_b_sorted.tsv`：SHAP SNP 重要性表。
- `pedalsole_b_final_model.assoc.txt`：GWAS 关联分析结果。
- `result_output/`：图片输出目录；如果不存在，程序会自动创建。

> 正式分析时，SHAP 表、GWAS 文件、基因型数据和模型必须来自同一批位点及同一次分析，不能混用不同版本的结果。

---

## 3. Conda 环境和依赖

### 3.1 进入 mtrn 环境

```bash
conda activate mtrn
```

### 3.2 安装绘图依赖

```bash
conda install -n mtrn -c conda-forge numpy pandas matplotlib
```

检查程序是否能够启动：

```bash
python plot_interpretation.py --help
```

如果不希望手动激活环境，也可以使用：

```bash
conda run -n mtrn python plot_interpretation.py --help
```

---

## 4. 输入文件格式

### 4.1 SHAP SNP 重要性表

文件应为制表符分隔的 TSV 文本，必须包含以下表头：

| 列名 | 含义 |
|---|---|
| `SNP` | SNP 标识，建议使用 `染色体_位置`，例如 `10_23235013` |
| `abs_SHAP_L` | SNP 对 L\* 的平均绝对 SHAP 贡献 |
| `abs_SHAP_a` | SNP 对 a\* 的平均绝对 SHAP 贡献 |
| `abs_SHAP_b` | SNP 对 b\* 的平均绝对 SHAP 贡献 |
| `abs_SHAP_overall` | SNP 对三个表型的综合贡献 |

格式示例：

```text
SNP	abs_SHAP_L	abs_SHAP_a	abs_SHAP_b	abs_SHAP_overall
10_23235013	0.010419648	0.002826343	0.009277827	0.0075079394
15_56056622	0.008778069	0.002735992	0.007990963	0.0065016747
```

程序会检查：

- 必需列是否存在；
- SNP 名称是否为空或重复；
- SHAP 值是否为有限的非负数；
- 是否存在异常巨大的 SHAP 值。

无效行会被跳过；重复 SNP 会导致程序停止并报告错误。异常极值只会产生警告，不会被程序自动修改。

### 4.2 GWAS 关联分析表

文件应为制表符分隔文本。默认使用以下三列：

| 默认列名 | 含义 |
|---|---|
| `chr` | 染色体编号 |
| `ps` | SNP 在染色体上的物理位置 |
| `p_wald` | GWAS Wald 检验 P 值 |

格式示例：

```text
chr	rs	ps	p_wald
1	1:95228	95228	8.411641e-01
1	1:95318	95318	4.974961e-01
```

GWAS 文件可以包含其他列，绘图时只读取染色体、物理位置和 P 值三列。

---

## 5. 一次生成三张图

在脚本和输入文件所在目录运行：

```bash
conda run -n mtrn python plot_interpretation.py all \
  --shap shap_snp_importance_b_sorted.tsv \
  --gwas pedalsole_b_final_model.assoc.txt \
  --out-dir result_output \
  --heatmap-rank-by abs_SHAP_b \
  --heatmap-top-n 11 \
  --heatmap-scale column \
  --bar-metric abs_SHAP_overall \
  --bar-top-n 10 \
  --bar-normalize \
  --highlight-metric abs_SHAP_b \
  --highlight-top-n 4000 \
  --max-points 300000 \
  --chunksize 250000 \
  --seed 42 \
  --dpi 300
```

程序会在 `result_output` 中生成：

```text
result_output/
├── shap_heatmap.png
├── shap_bar.png
└── manhattan.png
```

命令执行结束后还会向标准输出返回 JSON，例如：

```json
{
  "status": "ok",
  "outputs": [
    "result_output/shap_heatmap.png",
    "result_output/shap_bar.png",
    "result_output/manhattan.png"
  ],
  "metadata": {
    "manhattan": {
      "valid_tests": 3218573,
      "rendered_points": 153575,
      "highlighted_points": 4000,
      "bonferroni_0.05": 1.553483484761725e-08,
      "bonferroni_0.01": 3.1069669695234505e-09
    }
  }
}
```

桌面软件可以读取该 JSON，判断任务是否成功并取得三张图片的路径。

---

## 6. 分别生成每张图

### 6.1 SHAP 贡献热图

```bash
conda run -n mtrn python plot_interpretation.py heatmap \
  --shap shap_snp_importance_b_sorted.tsv \
  --output result_output/shap_heatmap.png \
  --rank-by abs_SHAP_b \
  --top-n 11 \
  --scale column \
  --dpi 300
```

热图首先按照 `--rank-by` 指定的指标选出 Top SNP，然后同时显示这些 SNP 的 L\*、a\*、b\* 和综合贡献。

#### 热图参数

| 参数 | 是否必需 | 默认值 | 说明 |
|---|---:|---:|---|
| `--shap` | 是 | 无 | SHAP SNP 重要性 TSV 文件路径 |
| `--output` | 是 | 无 | 输出图片路径；扩展名建议使用 `.png` 或 `.pdf` |
| `--rank-by` | 否 | `abs_SHAP_b` | 选择 Top SNP 时使用的 SHAP 指标 |
| `--top-n` | 否 | `11` | 热图显示的 SNP 数量 |
| `--scale` | 否 | `column` | 热图数值缩放方式 |
| `--dpi` | 否 | `300` | 输出分辨率 |

`--rank-by` 可选值：

- `abs_SHAP_L`：按照 L\* 贡献排序；
- `abs_SHAP_a`：按照 a\* 贡献排序；
- `abs_SHAP_b`：按照 b\* 贡献排序；
- `abs_SHAP_overall`：按照综合贡献排序。

`--scale` 可选值：

- `column`：每个表型列分别缩放到 0–1，适合比较一个 SNP 在不同表型排名中的相对位置，也是推荐设置；
- `global`：四个表型共用同一个全局范围；
- `none`：直接显示原始 SHAP 值，不做缩放。

> 使用 `column` 时，热图单元格中的数值是缩放后的相对值，不是原始 SHAP 值。

### 6.2 Top SNP 柱状图

```bash
conda run -n mtrn python plot_interpretation.py bar \
  --shap shap_snp_importance_b_sorted.tsv \
  --output result_output/shap_bar.png \
  --metric abs_SHAP_overall \
  --top-n 10 \
  --normalize \
  --dpi 300
```

柱状图会从完整 SHAP 表中按照指定指标独立选出 Top SNP，不依赖热图已经筛选出的 SNP。

#### 柱状图参数

| 参数 | 是否必需 | 默认值 | 说明 |
|---|---:|---:|---|
| `--shap` | 是 | 无 | SHAP SNP 重要性 TSV 文件路径 |
| `--output` | 是 | 无 | 输出图片路径 |
| `--metric` | 否 | `abs_SHAP_overall` | 柱状图排序和展示的 SHAP 指标 |
| `--top-n` | 否 | `10` | 展示的 SNP 数量 |
| `--normalize` | 否 | 关闭 | 将最大贡献设为 1，其他 SNP 按比例缩放 |
| `--dpi` | 否 | `300` | 输出分辨率 |

如果需要显示原始 SHAP 数值，删除 `--normalize`：

```bash
conda run -n mtrn python plot_interpretation.py bar \
  --shap shap_snp_importance_b_sorted.tsv \
  --output result_output/shap_bar_raw.png \
  --metric abs_SHAP_overall \
  --top-n 10
```

### 6.3 GWAS Manhattan 图

```bash
conda run -n mtrn python plot_interpretation.py manhattan \
  --gwas pedalsole_b_final_model.assoc.txt \
  --shap shap_snp_importance_b_sorted.tsv \
  --output result_output/manhattan.png \
  --highlight-metric abs_SHAP_b \
  --highlight-top-n 4000 \
  --chr-col chr \
  --pos-col ps \
  --p-col p_wald \
  --max-points 300000 \
  --chunksize 250000 \
  --seed 42 \
  --dpi 300
```

Manhattan 图使用交替颜色区分染色体，并自动根据有效 GWAS 位点总数计算 Bonferroni 0.05 和 0.01 阈值。提供 `--shap` 后，SHAP 排名前列且能够匹配到 GWAS 坐标的 SNP 会以红色突出显示。

SHAP SNP 名称支持以下两种格式：

```text
10_23235013
10:23235013
```

#### Manhattan 图参数

| 参数 | 是否必需 | 默认值 | 说明 |
|---|---:|---:|---|
| `--gwas` | 是 | 无 | GWAS 关联分析文件路径 |
| `--output` | 是 | 无 | 输出图片路径 |
| `--shap` | 否 | 无 | 用于突出显示重要 SNP 的 SHAP 表 |
| `--highlight-metric` | 否 | `abs_SHAP_b` | 选择突出显示 SNP 时采用的 SHAP 指标 |
| `--highlight-top-n` | 否 | `4000` | 尝试突出显示的 Top SHAP SNP 数量 |
| `--chr-col` | 否 | `chr` | GWAS 文件中的染色体列名 |
| `--pos-col` | 否 | `ps` | GWAS 文件中的物理位置列名 |
| `--p-col` | 否 | `p_wald` | GWAS 文件中的 P 值列名 |
| `--max-points` | 否 | `300000` | 普通背景位点的最大抽样数量 |
| `--chunksize` | 否 | `250000` | 每次从 GWAS 文件读取的行数 |
| `--seed` | 否 | `42` | 随机抽样种子；固定后可重复生成同样的图片 |
| `--dpi` | 否 | `300` | 输出分辨率 |

参数调整建议：

- 普通计算机建议保留 `--max-points 300000` 和 `--chunksize 250000`；
- 内存不足时，可以把 `--chunksize` 调小到 `100000`；
- 希望显示更多普通 GWAS 位点时，可以提高 `--max-points`，但图片文件和运行时间会增加；
- 不需要 SHAP 红色高亮时，删除 `--shap`、`--highlight-metric` 和 `--highlight-top-n`。

> `all` 命令默认假定 GWAS 列名为 `chr`、`ps` 和 `p_wald`。如果文件使用其他列名，请单独运行 `manhattan` 命令并通过 `--chr-col`、`--pos-col`、`--p-col` 指定。

---

## 7. `all` 命令参数汇总

| 参数 | 是否必需 | 默认值 | 说明 |
|---|---:|---:|---|
| `--shap` | 是 | 无 | SHAP SNP 重要性表 |
| `--gwas` | 是 | 无 | GWAS 关联分析表 |
| `--out-dir` | 是 | 无 | 三张图片的输出目录 |
| `--heatmap-rank-by` | 否 | `abs_SHAP_b` | 热图 Top SNP 排序指标 |
| `--heatmap-top-n` | 否 | `11` | 热图显示的 SNP 数量 |
| `--heatmap-scale` | 否 | `column` | 热图缩放方式 |
| `--bar-metric` | 否 | `abs_SHAP_overall` | 柱状图展示指标 |
| `--bar-top-n` | 否 | `10` | 柱状图显示的 SNP 数量 |
| `--bar-normalize` | 否 | 关闭 | 是否将柱状图数值缩放到 0–1 |
| `--highlight-metric` | 否 | `abs_SHAP_b` | Manhattan 图红色 SNP 的排序指标 |
| `--highlight-top-n` | 否 | `4000` | Manhattan 图尝试突出显示的 SNP 数量 |
| `--max-points` | 否 | `300000` | Manhattan 图普通背景点的最大数量 |
| `--chunksize` | 否 | `250000` | GWAS 分块读取大小 |
| `--seed` | 否 | `42` | 随机抽样种子 |
| `--dpi` | 否 | `300` | 三张图片的输出分辨率 |

---

## 8. 输出格式

输出格式由 `--output` 文件扩展名决定。推荐：

- `.png`：适合桌面软件预览和论文初稿；
- `.pdf`：适合论文排版和后期矢量编辑；
- `.svg`：适合网页或矢量编辑软件。

例如输出 PDF：

```bash
conda run -n mtrn python plot_interpretation.py heatmap \
  --shap shap_snp_importance_b_sorted.tsv \
  --output result_output/shap_heatmap.pdf
```

`all` 命令固定生成 PNG。如果需要 PDF 或 SVG，请分别运行三个子命令并指定对应扩展名。

---

## 9. 在离线桌面软件中调用

推荐让界面程序通过后台进程运行绘图命令，不要在界面主线程中直接绘图。尤其是 Manhattan 图可能需要较长时间。

Python 调用示例：

```python
import json
import subprocess

command = [
    "conda", "run", "-n", "mtrn",
    "python", "plot_interpretation.py", "all",
    "--shap", "shap_snp_importance_b_sorted.tsv",
    "--gwas", "pedalsole_b_final_model.assoc.txt",
    "--out-dir", "result_output",
    "--bar-normalize",
]

completed = subprocess.run(
    command,
    check=True,
    capture_output=True,
    text=True,
)

result = json.loads(completed.stdout.strip().splitlines()[-1])
print(result["outputs"])
```

软件界面可以将：

- `shap_heatmap.png` 显示在“SHAP Contribution Heatmap”区域；
- `shap_bar.png` 显示在“Top SNPs by Overall Contribution”区域；
- `manhattan.png` 显示在“GWAS Overview”区域。

---

## 10. 常见问题

### 10.1 提示缺少 Python 软件包

错误示例：

```text
ModuleNotFoundError: No module named 'matplotlib'
```

解决方法：

```bash
conda install -n mtrn -c conda-forge numpy pandas matplotlib
```

### 10.2 找不到输入文件

错误通常由当前工作目录不正确或文件路径写错引起。可以改用绝对路径：

```bash
conda run -n mtrn python /完整路径/plot_interpretation.py all \
  --shap /完整路径/shap_snp_importance_b_sorted.tsv \
  --gwas /完整路径/pedalsole_b_final_model.assoc.txt \
  --out-dir /完整路径/result_output
```

### 10.3 SHAP 表缺少列

错误示例：

```text
ValueError: SHAP table is missing columns: [...]
```

检查 SHAP 文件第一行是否包含：

```text
SNP  abs_SHAP_L  abs_SHAP_a  abs_SHAP_b  abs_SHAP_overall
```

同时确认文件是制表符分隔，而不是逗号分隔。

### 10.4 GWAS 表列名不同

如果实际列名不是 `chr`、`ps`、`p_wald`，单独运行 Manhattan 图并指定列名：

```bash
conda run -n mtrn python plot_interpretation.py manhattan \
  --gwas association.txt \
  --output result_output/manhattan.png \
  --chr-col chromosome \
  --pos-col position \
  --p-col pvalue
```

### 10.5 Manhattan 图运行较慢或内存不足

可以减少每批读取行数和最终显示点数：

```bash
conda run -n mtrn python plot_interpretation.py manhattan \
  --gwas pedalsole_b_final_model.assoc.txt \
  --output result_output/manhattan.png \
  --chunksize 100000 \
  --max-points 150000
```

### 10.6 图中出现极端 SHAP 值警告

绘图程序不会自动删除或截断极端 SHAP 值。应检查：

- SHAP 计算是否稳定；
- 模型输入是否正确标准化；
- SHAP 数组维度是否与 SNP 顺序一致；
- 不同模型或不同 SNP 数量的结果是否被混用。

在确认 SHAP 结果可靠之前，不建议对异常极值进行生物学解释。

---

## 11. 推荐的正式运行命令

对于当前 GenoPhe3D 第四步数据，推荐使用：

```bash
conda run -n mtrn python plot_interpretation.py all \
  --shap shap_snp_importance_b_sorted.tsv \
  --gwas pedalsole_b_final_model.assoc.txt \
  --out-dir result_output \
  --heatmap-rank-by abs_SHAP_b \
  --heatmap-top-n 11 \
  --heatmap-scale column \
  --bar-metric abs_SHAP_overall \
  --bar-top-n 10 \
  --bar-normalize \
  --highlight-metric abs_SHAP_b \
  --highlight-top-n 4000 \
  --max-points 300000 \
  --chunksize 250000 \
  --seed 42 \
  --dpi 300
```

该命令适合作为离线软件“Run Interpretation”按钮对应的后台执行命令。

````

## 5.1SHAP 热图

```shell
conda run -n genophe3d python plot_interpretation.py heatmap \
  --shap shap_snp_importance_b_sorted.tsv \
  --output shap_heatmap.png \
  --rank-by abs_SHAP_b \
  --top-n 11 \
  --scale column
```



## 5.2Top SNP 柱状图

```shell
conda run -n genophe3d python plot_interpretation.py bar \
  --shap shap_snp_importance_b_sorted.tsv \
  --output shap_bar.png \
  --metric abs_SHAP_overall \
  --top-n 10 \
  --normalize
```



## 5.3Manhattan 图：

```shell
conda run -n genophe3d python plot_interpretation.py manhattan \
  --gwas pedalsole_b_final_model.assoc.txt \
  --shap shap_snp_importance_b_sorted.tsv \
  --output manhattan.png \
  --highlight-metric abs_SHAP_b \
  --highlight-top-n 4000 \
  --max-points 300000
```


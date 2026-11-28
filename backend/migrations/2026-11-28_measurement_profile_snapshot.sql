-- 为测量记录增加身体档案快照
-- 目的：BMI / 体脂率使用测量当时的体重、年龄、性别，之后修改档案不影响历史报告。

ALTER TABLE `measurements`
  ADD COLUMN `weight` float DEFAULT NULL COMMENT '测量时体重(kg)',
  ADD COLUMN `age` int(11) DEFAULT NULL COMMENT '测量时年龄',
  ADD COLUMN `gender` varchar(10) DEFAULT NULL COMMENT '测量时性别 male/female';

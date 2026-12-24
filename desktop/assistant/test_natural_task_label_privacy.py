"""Only the current local short title; not a model admission policy."""
from unittest import TestCase
from .natural_dsh import local_task_label,_valid_goal


class NaturalLabelPrivacy(TestCase):
    def test_obvious_private_paths_and_uris_are_suppressed_before_truncation(self):
        for text in (
            '整理 /Users/虚构/记录',
            '请帮我查看给定文件的相关记录及内容/Users/虚构/记录',
            '整理 /home/虚构/记录','整理 /tmp/虚构/记录',
            '核对 /etc/虚构','查 /var/虚构','浏览 /Volumes/虚构',
            '打开 ~/虚构/记录',r'打开 ~\虚构\记录',
            '阅读 C:/虚构/记录',r'阅读 C:\虚构\记录',
            r'整理 \\虚构主机\记录',
            '对比 ftp://fiction.example/read','查看 www.fiction.example',
            '检查 git+ssh://fiction.example/project',
            '读取 file:///fiction/read','查看 localhost',
            '核对 127.0.0.1','整理 身份证信息','核对 银行卡信息',
        ):
            with self.subTest(text=text):
                self.assertEqual(local_task_label(text),'')
                self.assertTrue(_valid_goal(text,False)) # no change to model goal shape

    def test_control_and_invisible_format_are_suppressed(self):
        for code in (0,9,127,0x85,0x200b,0x202e,0x2067,0x2028,0x2029,0xfeff,0xd800):
            with self.subTest(code=code):
                self.assertEqual(local_task_label('请查看'+chr(code)+'公开资料'),'')

    def test_existing_private_patterns_remain_suppressed(self):
        for text in ('请查看密码','虚构邮箱 fiction@example.test',
                     '查询 https://fiction.example','查看 12345678','查看 abcdefghijklmnop'):
            self.assertEqual(local_task_label(text),'')

    def test_normal_public_language_retains_current_title_and_truncation(self):
        self.assertEqual(local_task_label('  请帮我解释   月亮为何有圆缺  '),'请帮我解释 月亮为何有圆缺')
        goal='请解释潮汐与月球的关系并举一个简单的日常科学示例'
        self.assertEqual(local_task_label(goal),goal[:20]+'…')

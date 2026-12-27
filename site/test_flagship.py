import unittest
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
SITE=Path(__file__).resolve().parent
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.references=[]; self.scenes=[]; self.h1=0; self.main=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'id' in attrs:self.ids.append(attrs['id'])
        if tag=='h1':self.h1+=1
        if tag=='main':self.main+=1
        if tag=='button' and 'data-scene' in attrs:self.scenes.append(attrs['data-scene'])
        for key in ('href','src'):
            if key in attrs:self.references.append((tag,key,attrs[key]))
class Flagship(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html=(SITE/'index.html').read_text();cls.css=(SITE/'flagship.css').read_text();cls.js=(SITE/'flagship.js').read_text();cls.page=Page();cls.page.feed(cls.html)
    def test_structure(self):
        self.assertEqual(self.page.h1,1);self.assertEqual(self.page.main,1);self.assertEqual(len(self.page.ids),len(set(self.page.ids)))
        self.assertEqual(set(self.page.scenes),{'voice','desktop','change','guide','work','remember'})
        for tag,key,url in self.page.references:
            parsed=urlsplit(url)
            if parsed.scheme or parsed.netloc:continue
            if not parsed.path and parsed.fragment:self.assertIn(parsed.fragment,self.page.ids)
            elif parsed.path:
                relative=parsed.path.lstrip('/')
                self.assertTrue((SITE/relative).exists() or (SITE.parent/relative).exists(),relative)
    def test_local_only(self):
        self.assertIn("connect-src 'none'",self.html);self.assertIn("form-action 'none'",self.html)
        self.assertNotRegex(self.js,r'\b(fetch|XMLHttpRequest|WebSocket|getUserMedia|eval|innerHTML)\b')
        self.assertIn('textContent',self.js)
        for id in ('demo-stop','demo-reset','demo-pose','demo-response','demo-command'):self.assertIn(id,self.page.ids)
        for i in range(3):
            for prefix in ('demo-row-','demo-tag-','mock-row-'):self.assertIn(prefix+str(i),self.page.ids)
    def test_design(self):
        self.assertIn('旗舰版体验预览',self.html);self.assertIn('horizon.js',self.html);self.assertIn('motion.html',self.html);self.assertIn('docs/echo/index.html',self.html)
        self.assertIn('prefers-reduced-motion',self.css);self.assertIn('@media',self.css)
        for pose in ('listening','focused','confused'):
            self.assertTrue((SITE/'assets'/f'black-hole-{pose}.png').is_file())
if __name__=='__main__':unittest.main()

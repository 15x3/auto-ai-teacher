import unittest
import numpy as np
from types import SimpleNamespace
from draft_test import exercise
from win_probe import identify,TARGET

class Field:
    def __init__(self,value=''):
        self.Value=value
        self.calls=[]
    def SetValue(self,value,waitTime=0):
        self.calls.append(value)
        self.Value=value

class Tests(unittest.TestCase):
    def test_cycle(self):
        f=Field()
        self.assertEqual(exercise(lambda:(1,f)),'VERIFIED_CLEARED')
        self.assertEqual(f.Value,'')
        self.assertEqual(len(f.calls),2)

    def test_occupied(self):
        f=Field('user')
        self.assertEqual(exercise(lambda:(1,f)),'DRAFT_OCCUPIED')
        self.assertEqual(f.calls,[])

    def test_switched(self):
        f=Field()
        ids=iter([1,2])
        self.assertEqual(exercise(lambda:(next(ids),f)),'CHECK_MANUALLY')
        self.assertEqual(len(f.calls),1)

    def test_edited(self):
        f=Field()
        def resolve():
            if f.calls:
                f.Value+='user'
            return 1,f
        self.assertEqual(exercise(resolve),'CHECK_MANUALLY')
        self.assertTrue(f.Value.endswith('user'))

    def test_title(self):
        img=np.zeros((700,1000,3),dtype=np.uint8)
        img[45,280]=255
        for name,score,ok in [(TARGET,1,True),(TARGET+'备用',1,False),(TARGET,.8,False)]:
            self.assertEqual(identify(lambda *a,**k: SimpleNamespace(txts=[name],scores=[score]),img),ok)

if __name__=='__main__':
    unittest.main()

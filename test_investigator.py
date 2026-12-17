import unittest
from unittest.mock import patch,Mock
import investigator as review

class Investigation(unittest.TestCase):
    def setUp(self):
        self.case=review.lab.Case(service='Billing',fault='Leak',minute=23,rate=2)
        self.request=Mock(headers={'x-rewind':'1'})

    @patch.object(review.lab,'memory',return_value=['past case'])
    @patch.object(review,'ollama',side_effect=[review.model,'hypothesis','challenge','plan'])
    def test_review(self,call,memory):
        result=review.investigate(self.case,self.request)
        self.assertEqual(result['brief']['plan'],'plan')
        first=call.call_args_list[1].kwargs['prompt']
        self.assertNotIn('"fault"',first)
        self.assertNotIn('past case',first)
        self.assertIn('past case',call.call_args_list[2].kwargs['prompt'])
        self.assertIn('challenge',call.call_args_list[3].kwargs['prompt'])

    @patch.object(review.lab,'memory',return_value=[])
    @patch.object(review,'ollama',side_effect=RuntimeError())
    def test_missing_model(self,call,memory):
        result=review.investigate(self.case,self.request)
        self.assertIsNone(result['model'])
        self.assertNotIn('hypothesis',result['brief'])

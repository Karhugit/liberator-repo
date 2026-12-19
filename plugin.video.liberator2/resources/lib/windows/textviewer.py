# -*- coding: utf-8 -*-
from windows.base import BaseDialog


class TextViewer(BaseDialog):
    def __init__(self, xml_filename='textviewer.xml', heading='', text='', font_size='small'):
        super().__init__(xml_filename)
        self.heading = str(heading or '').replace('[B]', '').replace('[/B]', '')
        self.text = str(text or '')
        self.font_size = 'large' if font_size == 'large' else 'small'
        self.focus_id = 2060 if self.font_size == 'small' else 2061
        self._set_properties()

    def _set_properties(self):
        self.setProperty('text', self.text)
        self.setProperty('heading', self.heading)
        self.setProperty('font_size', self.font_size)

    def onInit(self):
        self.set_focus_id(self.focus_id)

    def run(self):
        self.doModal()
        self.clearProperties()

    def onAction(self, action):
        action_id = action.getId() if hasattr(action, 'getId') else action
        if action_id in self.closing_actions or action in self.closing_actions:
            self.close()

/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
import { useState } from 'react';
import { t } from '@apache-superset/core/translation';
import { styled } from '@apache-superset/core/theme';
import { Button, Input } from '@superset-ui/core/components';
import { Icons } from '@superset-ui/core/components/Icons';

type MessageInputProps = {
  disabled?: boolean;
  loading?: boolean;
  onSend: (message: string) => void;
};

const InputRow = styled.div`
  display: flex;
  gap: ${({ theme }) => theme.sizeUnit * 2}px;
  align-items: flex-end;
`;

export default function MessageInput({
  disabled,
  loading,
  onSend,
}: MessageInputProps) {
  const [message, setMessage] = useState('');
  const canSend = message.trim().length > 0 && !disabled && !loading;

  const send = () => {
    const trimmed = message.trim();
    if (!trimmed || !canSend) {
      return;
    }
    onSend(trimmed);
    setMessage('');
  };

  return (
    <InputRow>
      <Input.TextArea
        aria-label={t('Ask Upesi AI')}
        autoSize={{ minRows: 2, maxRows: 5 }}
        disabled={disabled || loading}
        onChange={event => setMessage(event.target.value)}
        onPressEnter={event => {
          if (!event.shiftKey) {
            event.preventDefault();
            send();
          }
        }}
        placeholder={t('Ask for a SQL query')}
        value={message}
      />
      <Button
        aria-label={t('Send')}
        disabled={!canSend}
        icon={<Icons.RightOutlined iconSize="m" />}
        loading={loading}
        onClick={send}
        type="primary"
      />
    </InputRow>
  );
}

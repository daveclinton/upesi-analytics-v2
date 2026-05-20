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
import { AiSender } from 'src/components/Ai';

type MessageInputProps = {
  disabled?: boolean;
  loading?: boolean;
  onCancel: () => void;
  onSend: (message: string) => void;
};

const SenderWrapper = styled.div`
  width: 100%;
  box-sizing: border-box;

  .ant-sender {
    width: 100%;
  }
`;

export default function MessageInput({
  disabled,
  loading,
  onCancel,
  onSend,
}: MessageInputProps) {
  const [message, setMessage] = useState('');

  const send = (nextMessage: string) => {
    const trimmed = nextMessage.trim();
    if (!trimmed || disabled || loading) {
      return;
    }
    onSend(trimmed);
    setMessage('');
  };

  return (
    <SenderWrapper>
      <AiSender
        autoSize={{ minRows: 2, maxRows: 5 }}
        disabled={disabled}
        loading={loading}
        onCancel={onCancel}
        onChange={setMessage}
        onSubmit={send}
        placeholder={t('Ask for a SQL query')}
        submitType="enter"
        value={message}
      />
    </SenderWrapper>
  );
}

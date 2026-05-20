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
import { t } from '@apache-superset/core/translation';
import { css, styled } from '@apache-superset/core/theme';
import type { AiMessage } from './types';
import SqlSuggestion from './SqlSuggestion';

const Message = styled.div<{ role: AiMessage['role'] }>`
  ${({ role, theme }) => css`
    padding: ${theme.sizeUnit * 2}px;
    border: 1px solid ${theme.colorBorderSecondary};
    border-radius: ${theme.borderRadius}px;
    background: ${role === 'assistant'
      ? theme.colorBgContainer
      : theme.colorFillTertiary};
  `}
`;

const MessageLabel = styled.div`
  ${({ theme }) => css`
    margin-bottom: ${theme.sizeUnit}px;
    color: ${theme.colorTextSecondary};
    font-size: ${theme.fontSizeSM}px;
    font-weight: ${theme.fontWeightStrong};
  `}
`;

const MessageContent = styled.div`
  white-space: pre-wrap;
  word-break: break-word;
`;

const EmptyMessage = styled.div`
  color: ${({ theme }) => theme.colorTextSecondary};
`;

const MessageStack = styled.div`
  display: flex;
  flex-direction: column;
  gap: ${({ theme }) => theme.sizeUnit * 2}px;
`;

const WarningMessage = styled.div`
  margin-top: ${({ theme }) => theme.sizeUnit}px;
  color: ${({ theme }) => theme.colorWarningText};
`;

type MessageListProps = {
  messages: AiMessage[];
  onCopySql: (sql: string) => void;
  onInsertSql: (sql: string) => void;
  onValidateSql: (sql: string) => void;
};

export default function MessageList({
  messages,
  onCopySql,
  onInsertSql,
  onValidateSql,
}: MessageListProps) {
  if (messages.length === 0) {
    return (
      <EmptyMessage>
        {t('Ask Upesi AI to draft read-only SQL for the selected database.')}
      </EmptyMessage>
    );
  }

  return (
    <MessageStack>
      {messages.map(message => (
        <Message key={message.id} role={message.role}>
          <MessageLabel>
            {message.role === 'assistant' ? t('Upesi AI') : t('You')}
          </MessageLabel>
          <MessageContent>{message.content}</MessageContent>
          {message.sql && (
            <SqlSuggestion
              onCopy={onCopySql}
              onInsert={onInsertSql}
              onValidate={onValidateSql}
              sql={message.sql}
            />
          )}
          {message.warnings?.map(warning => (
            <WarningMessage key={warning}>{warning}</WarningMessage>
          ))}
        </Message>
      ))}
    </MessageStack>
  );
}

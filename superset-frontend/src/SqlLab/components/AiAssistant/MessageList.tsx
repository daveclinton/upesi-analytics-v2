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
import { Button, SafeMarkdown, Tooltip } from '@superset-ui/core/components';
import { Icons } from '@superset-ui/core/components/Icons';
import { AiBubbleList, type BubbleListProps } from 'src/components/Ai';
import type { AiMessage } from './types';
import SqlSuggestion from './SqlSuggestion';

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

const BubbleContent = styled.div`
  max-width: 100%;
`;

const EmptyMessage = styled.div`
  width: 100%;
  color: ${({ theme }) => theme.colorTextSecondary};
`;

const MessageStack = styled.div`
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: ${({ theme }) => theme.sizeUnit * 2}px;

  .ant-bubble-list {
    width: 100%;
  }
`;

const WarningMessage = styled.div`
  margin-top: ${({ theme }) => theme.sizeUnit}px;
  color: ${({ theme }) => theme.colorWarningText};
`;

type MessageListProps = {
  messages: AiMessage[];
  onCopySql: (sql: string) => void;
  onInsertSql: (sql: string) => void;
  onRetry: (messageId: string) => void;
  onValidateSql: (sql: string) => void;
};

const roles: BubbleListProps['roles'] = {
  assistant: {
    placement: 'start',
    shape: 'corner',
    variant: 'outlined',
  },
  user: {
    placement: 'end',
    shape: 'corner',
    variant: 'filled',
  },
};

export default function MessageList({
  messages,
  onCopySql,
  onInsertSql,
  onRetry,
  onValidateSql,
}: MessageListProps) {
  const items = messages.map(message => ({
    key: message.id,
    role: message.role,
    loading: message.status === 'loading' || message.status === 'updating',
    content: (
      <BubbleContent>
        <MessageLabel>
          {message.role === 'assistant' ? t('Upesi AI') : t('You')}
        </MessageLabel>
        <MessageContent>
          {message.role === 'assistant' ? (
            <SafeMarkdown source={message.content} />
          ) : (
            message.content
          )}
        </MessageContent>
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
      </BubbleContent>
    ),
    footer:
      message.role === 'assistant' ? (
        <Tooltip title={t('Retry')}>
          <Button
            buttonSize="small"
            buttonStyle="link"
            onClick={() => onRetry(message.id)}
          >
            <Icons.SyncOutlined iconSize="s" />
          </Button>
        </Tooltip>
      ) : undefined,
  }));

  if (messages.length === 0) {
    return (
      <EmptyMessage>
        {t('Ask Upesi AI to draft read-only SQL for the selected database.')}
      </EmptyMessage>
    );
  }

  return (
    <MessageStack>
      <AiBubbleList items={items} roles={roles} />
    </MessageStack>
  );
}

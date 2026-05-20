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
import { Button } from '@superset-ui/core/components';
import { Icons } from '@superset-ui/core/components/Icons';

const SqlBlock = styled.pre`
  ${({ theme }) => css`
    margin: ${theme.sizeUnit * 2}px 0;
    padding: ${theme.sizeUnit * 2}px;
    max-height: ${theme.sizeUnit * 48}px;
    overflow: auto;
    border: 1px solid ${theme.colorBorder};
    border-radius: ${theme.borderRadius}px;
    background: ${theme.colorBgLayout};
    color: ${theme.colorText};
    white-space: pre-wrap;
    word-break: break-word;
  `}
`;

const Actions = styled.div`
  display: flex;
  gap: ${({ theme }) => theme.sizeUnit}px;
  flex-wrap: wrap;
`;

type SqlSuggestionProps = {
  sql: string;
  onCopy: (sql: string) => void;
  onInsert: (sql: string) => void;
  onValidate: (sql: string) => void;
};

export default function SqlSuggestion({
  sql,
  onCopy,
  onInsert,
  onValidate,
}: SqlSuggestionProps) {
  return (
    <div>
      <SqlBlock>{sql}</SqlBlock>
      <Actions>
        <Button
          icon={<Icons.CopyOutlined iconSize="m" />}
          onClick={() => onCopy(sql)}
          size="small"
        >
          {t('Copy')}
        </Button>
        <Button
          icon={<Icons.EditOutlined iconSize="m" />}
          onClick={() => onInsert(sql)}
          size="small"
        >
          {t('Insert')}
        </Button>
        <Button
          icon={<Icons.CheckCircleOutlined iconSize="m" />}
          onClick={() => onValidate(sql)}
          size="small"
        >
          {t('Validate')}
        </Button>
      </Actions>
    </div>
  );
}
